"""Main PyQt6 window for the offline equity assistant."""

from dataclasses import replace
from pathlib import Path
from typing import List, Optional

from PIL.ImageQt import ImageQt
from PyQt6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QGuiApplication, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config import AssistantConfig, ConfigStore
from ..equity_calculator import EquityCalculator
from ..models import Card, EquityRequest, EquityResult, RANKS, SUITS, ScreenRegion
from ..region_selector import RegionSelector, current_display_signature, virtual_geometry
from ..sample_export import export_sample
from ..screen_capture import QtScreenCapture, ScreenCaptureBackend

CARD_CODES = tuple(rank + suit for rank in RANKS[::-1] for suit in SUITS)
SUIT_SYMBOLS = {"C": "♣", "D": "♦", "H": "♥", "S": "♠"}


class WorkerSignals(QObject):
    completed = pyqtSignal(int, object)
    failed = pyqtSignal(int, str)


class EquityWorker(QRunnable):
    def __init__(self, request_id: int, request: EquityRequest, calculator: EquityCalculator) -> None:
        super().__init__()
        self.request_id = request_id
        self.request = request
        self.calculator = calculator
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            self.signals.completed.emit(self.request_id, self.calculator.calculate(self.request))
        except Exception as exc:  # surfaced in the GUI rather than killing a Qt worker
            self.signals.failed.emit(self.request_id, str(exc))


class MainWindow(QMainWindow):
    """A read-only poker equity calculator with two explicit screen regions."""

    def __init__(
        self,
        config_store: Optional[ConfigStore] = None,
        capture_backend: Optional[ScreenCaptureBackend] = None,
        calculator: Optional[EquityCalculator] = None,
    ) -> None:
        super().__init__()
        self.config_store = config_store or ConfigStore()
        self.capture_backend = capture_backend or QtScreenCapture()
        self.calculator = calculator or EquityCalculator()
        self.config = self.config_store.load()
        self.thread_pool = QThreadPool.globalInstance()
        self.request_id = 0
        self.calculation_running = False
        self.pending_recalculation = False
        self.auto_calculate_timer = QTimer(self)
        self.auto_calculate_timer.setSingleShot(True)
        self.auto_calculate_timer.setInterval(350)
        self.auto_calculate_timer.timeout.connect(self.calculate)
        self.selector: Optional[RegionSelector] = None
        self.hole_image = None
        self.community_image = None

        self.setWindowTitle("德州扑克胜率助手")
        self.resize(920, 700)
        self._build_ui()
        self._load_config_into_ui()
        self._validate_saved_display()

    def _build_ui(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)

        title = QLabel("德州扑克胜率助手")
        title.setFont(QFont("", 20, QFont.Weight.Bold))
        subtitle = QLabel("仅截取你选择的两个区域；不提供下注建议，不执行鼠标操作。")
        subtitle.setStyleSheet("color: #666;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        roi_group = QGroupBox("1. 选择牌面区域")
        roi_layout = QGridLayout(roi_group)
        self.hole_select_button = QPushButton("框选手牌区域")
        self.community_select_button = QPushButton("框选公共牌区域")
        self.refresh_button = QPushButton("刷新两个预览")
        self.hole_preview = self._preview_label("尚未选择手牌区域")
        self.community_preview = self._preview_label("尚未选择公共牌区域")
        roi_layout.addWidget(self.hole_select_button, 0, 0)
        roi_layout.addWidget(self.community_select_button, 0, 1)
        roi_layout.addWidget(self.refresh_button, 0, 2)
        roi_layout.addWidget(self.hole_preview, 1, 0, 1, 1)
        roi_layout.addWidget(self.community_preview, 1, 1, 1, 2)
        layout.addWidget(roi_group)

        cards_group = QGroupBox("2. 确认牌面（MVP 使用手动选择；自动识牌接口已预留）")
        cards_layout = QGridLayout(cards_group)
        self.hole_boxes = [self._card_combo(False) for _ in range(2)]
        self.community_boxes = [self._card_combo(True) for _ in range(5)]
        cards_layout.addWidget(QLabel("手牌"), 0, 0)
        for index, combo in enumerate(self.hole_boxes):
            cards_layout.addWidget(combo, 0, index + 1)
        cards_layout.addWidget(QLabel("公共牌"), 1, 0)
        for index, combo in enumerate(self.community_boxes):
            cards_layout.addWidget(combo, 1, index + 1)
        layout.addWidget(cards_group)

        options_group = QGroupBox("3. 计算设置")
        options_layout = QFormLayout(options_group)
        self.opponent_count = QSpinBox()
        self.opponent_count.setRange(1, 9)
        self.simulations = QSpinBox()
        self.simulations.setRange(100, 2_000_000)
        self.simulations.setSingleStep(5_000)
        self.seed = QSpinBox()
        self.seed.setRange(-1, 2_147_483_647)
        self.seed.setSpecialValueText("随机")
        self.auto_calculate = QCheckBox("牌面或设置变化时自动重新计算")
        options_layout.addRow("对手人数（随机合法手牌）", self.opponent_count)
        options_layout.addRow("模拟次数", self.simulations)
        options_layout.addRow("随机种子", self.seed)
        options_layout.addRow("", self.auto_calculate)
        layout.addWidget(options_group)

        action_layout = QHBoxLayout()
        self.calculate_button = QPushButton("计算胜率")
        self.calculate_button.setDefault(True)
        self.export_button = QPushButton("导出识别样本")
        action_layout.addWidget(self.calculate_button)
        action_layout.addWidget(self.export_button)
        action_layout.addStretch()
        layout.addLayout(action_layout)

        result_group = QGroupBox("结果")
        result_layout = QGridLayout(result_group)
        self.result_labels = {}
        for index, key in enumerate(("Win", "Tie", "Loss", "Equity")):
            caption = QLabel(key)
            value = QLabel("—")
            value.setFont(QFont("", 17, QFont.Weight.Bold))
            result_layout.addWidget(caption, 0, index)
            result_layout.addWidget(value, 1, index)
            self.result_labels[key] = value
        self.details = QLabel("尚未计算")
        self.status = QLabel("请框选两个区域并确认牌面。")
        self.status.setWordWrap(True)
        result_layout.addWidget(self.details, 2, 0, 1, 4)
        result_layout.addWidget(self.status, 3, 0, 1, 4)
        layout.addWidget(result_group)

        self.setCentralWidget(central)
        self.hole_select_button.clicked.connect(lambda: self._start_selection("hole"))
        self.community_select_button.clicked.connect(lambda: self._start_selection("community"))
        self.refresh_button.clicked.connect(self.refresh_previews)
        self.calculate_button.clicked.connect(self.calculate)
        self.export_button.clicked.connect(self.export_samples)
        for combo in self.hole_boxes + self.community_boxes:
            combo.currentIndexChanged.connect(self._input_changed)
        self.opponent_count.valueChanged.connect(self._input_changed)
        self.simulations.valueChanged.connect(self._input_changed)
        self.seed.valueChanged.connect(self._input_changed)

    @staticmethod
    def _preview_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumHeight(145)
        label.setStyleSheet("border: 1px solid #aaa; background: #202124; color: #ddd;")
        return label

    @staticmethod
    def _card_combo(allow_empty: bool) -> QComboBox:
        combo = QComboBox()
        if allow_empty:
            combo.addItem("—", None)
        for code in CARD_CODES:
            combo.addItem(code[0] + SUIT_SYMBOLS[code[1]], code)
        return combo

    def _load_config_into_ui(self) -> None:
        self.opponent_count.setValue(self.config.opponent_count)
        self.simulations.setValue(self.config.simulations)
        self.seed.setValue(self.config.seed if self.config.seed is not None else -1)

    def _validate_saved_display(self) -> None:
        if self.config.display_signature is None:
            return
        if self.config.display_signature != current_display_signature():
            self.config = self.config.with_regions_invalidated()
            self.config_store.save(self.config)
            self.status.setText("显示器布局或缩放已变化，请重新框选两个区域。")
            return
        if self.config.hole_cards_region or self.config.community_cards_region:
            self.refresh_previews()

    def _frozen_virtual_desktop(self) -> QPixmap:
        geometry = virtual_geometry()
        canvas = QPixmap(geometry.size())
        canvas.fill(Qt.GlobalColor.black)
        painter = QPainter(canvas)
        for screen in QGuiApplication.screens():
            shot = screen.grabWindow(0)
            offset = screen.geometry().topLeft() - geometry.topLeft()
            painter.drawPixmap(offset, shot)
        painter.end()
        return canvas

    def _start_selection(self, target: str) -> None:
        try:
            frozen = self._frozen_virtual_desktop()
            selector = RegionSelector(frozen)
        except Exception as exc:
            self.show()
            self.activateWindow()
            self.status.setText(f"无法启动区域选择：{exc}")
            return
        self.hide()
        QGuiApplication.processEvents()
        self.selector = selector
        self.selector.selected.connect(lambda region: self._region_selected(target, region))
        self.selector.cancelled.connect(self._selection_cancelled)
        self.selector.show()

    def _selection_cancelled(self) -> None:
        self.show()
        self.activateWindow()
        self.status.setText("已取消框选，原区域保持不变。")

    def _region_selected(self, target: str, region: ScreenRegion) -> None:
        if target == "hole":
            self.hole_image = None
            self.hole_preview.clear()
            self.hole_preview.setText("请刷新手牌区域")
            self.config = replace(self.config, hole_cards_region=region)
        else:
            self.community_image = None
            self.community_preview.clear()
            self.community_preview.setText("请刷新公共牌区域")
            self.config = replace(self.config, community_cards_region=region)
        self.config = replace(self.config, display_signature=current_display_signature())
        self.config_store.save(self.config)
        self.show()
        self.activateWindow()
        self.refresh_previews()

    def refresh_previews(self) -> None:
        try:
            if self.config.display_signature and self.config.display_signature != current_display_signature():
                self.config = self.config.with_regions_invalidated()
                self.hole_image = None
                self.community_image = None
                self.hole_preview.clear()
                self.community_preview.clear()
                self.hole_preview.setText("显示器已变化，请重新框选")
                self.community_preview.setText("显示器已变化，请重新框选")
                self.config_store.save(self.config)
                raise ValueError("显示器布局已变化，请重新框选。")
            hole_image = None
            community_image = None
            if self.config.hole_cards_region:
                hole_image = self.capture_backend.capture(self.config.hole_cards_region)
            if self.config.community_cards_region:
                community_image = self.capture_backend.capture(self.config.community_cards_region)
            if hole_image is not None:
                self.hole_image = hole_image
                self._set_preview(self.hole_preview, hole_image)
            if community_image is not None:
                self.community_image = community_image
                self._set_preview(self.community_preview, community_image)
            if self.hole_image is not None and self.community_image is not None:
                self.status.setText("两个区域已刷新。自动识牌尚未配置，请手动确认牌面。")
        except Exception as exc:
            self.status.setText(f"截图失败：{exc}")

    @staticmethod
    def _set_preview(label: QLabel, image) -> None:
        pixmap = QPixmap.fromImage(ImageQt(image.convert("RGBA")))
        label.setPixmap(
            pixmap.scaled(
                label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _selected_cards(self):
        hole_codes = [combo.currentData() for combo in self.hole_boxes]
        if any(code is None for code in hole_codes):
            raise ValueError("请选择两张手牌。")
        community_codes = [combo.currentData() for combo in self.community_boxes]
        saw_empty = False
        for code in community_codes:
            if code is None:
                saw_empty = True
            elif saw_empty:
                raise ValueError("公共牌必须从左到右连续填写。")
        community_codes = [code for code in community_codes if code is not None]
        return tuple(Card.from_code(code) for code in hole_codes), tuple(
            Card.from_code(code) for code in community_codes
        )

    def _request(self) -> EquityRequest:
        hole_cards, community_cards = self._selected_cards()
        return EquityRequest(
            hole_cards=hole_cards,
            community_cards=community_cards,
            opponent_count=self.opponent_count.value(),
            simulations=self.simulations.value(),
            seed=None if self.seed.value() == -1 else self.seed.value(),
        )

    def calculate(self) -> None:
        if self.calculation_running:
            self.pending_recalculation = True
            self.status.setText("当前计算完成后将使用最新输入重新计算。")
            return
        try:
            request = self._request()
        except (TypeError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        self._save_preferences()
        self.request_id += 1
        self.calculation_running = True
        self.pending_recalculation = False
        worker = EquityWorker(self.request_id, request, self.calculator)
        worker.signals.completed.connect(self._calculation_complete)
        worker.signals.failed.connect(self._calculation_failed)
        self.calculate_button.setEnabled(False)
        self.status.setText("正在计算……")
        self.thread_pool.start(worker)

    def _calculation_complete(self, request_id: int, result: EquityResult) -> None:
        if request_id != self.request_id:
            return
        self.calculation_running = False
        self.calculate_button.setEnabled(True)
        values = {
            "Win": result.win_probability,
            "Tie": result.tie_probability,
            "Loss": result.loss_probability,
            "Equity": result.equity,
        }
        for key, value in values.items():
            self.result_labels[key].setText(f"{value * 100:.2f}%")
        method = "精确枚举" if result.calculation_method == "exact" else "Monte Carlo"
        self.details.setText(f"{method} · {result.samples:,} 个样本 · {result.elapsed_ms:.1f} ms")
        self.status.setText("计算完成。结果假设所有对手持有随机合法手牌。")
        self._run_pending_calculation()

    def _calculation_failed(self, request_id: int, message: str) -> None:
        if request_id != self.request_id:
            return
        self.calculation_running = False
        self.calculate_button.setEnabled(True)
        self.status.setText(f"计算失败：{message}")
        self._run_pending_calculation()

    def _run_pending_calculation(self) -> None:
        if self.pending_recalculation:
            self.pending_recalculation = False
            self.auto_calculate_timer.start(0)

    def _input_changed(self) -> None:
        if self.auto_calculate.isChecked():
            self.auto_calculate_timer.start()

    def _save_preferences(self) -> None:
        self.config = replace(
            self.config,
            opponent_count=self.opponent_count.value(),
            simulations=self.simulations.value(),
            seed=None if self.seed.value() == -1 else self.seed.value(),
        )
        self.config_store.save(self.config)

    def export_samples(self) -> None:
        if (
            self.hole_image is None
            or self.community_image is None
            or self.config.hole_cards_region is None
            or self.config.community_cards_region is None
        ):
            self.status.setText("请先框选并刷新两个区域。")
            return
        try:
            hole_cards, community_cards = self._selected_cards()
        except (TypeError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        destination = QFileDialog.getExistingDirectory(self, "选择样本保存目录")
        if not destination:
            return
        try:
            sample_dir = export_sample(
                Path(destination),
                self.hole_image,
                self.community_image,
                hole_cards,
                community_cards,
                self.config.hole_cards_region,
                self.config.community_cards_region,
                current_display_signature(),
            )
            self.status.setText(f"样本已导出：{sample_dir}")
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))
