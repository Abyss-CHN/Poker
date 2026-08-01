# 德州扑克胜率助手（Windows MVP）

这是一个独立于旧自动投注机器人的离线桌面程序。它只截取用户明确框选的两个区域，并根据用户确认的手牌、公共牌和对手人数计算德州扑克权益。

## MVP 功能

- 分别拖框选择“手牌区域”和“公共牌区域”；
- 只保存和截图这两个 ROI，不保存全屏；
- 显示两个区域的局部预览；
- 手动确认两张手牌和 0/3/4/5 张公共牌；
- 设置 1～9 名对手和模拟次数；
- 显示 Win、Tie、Loss 和 Equity；
- River 单个对手使用精确枚举，其他情况使用 Monte Carlo；
- 导出两个 ROI 图片和人工确认标签，用于训练单一牌桌样式的自动识牌器；
- 不连接远程策略服务，不给出 Fold/Call/Raise 建议，不加载或调用鼠标自动操作。

> 当前仓库没有完整、可离线发布的 52 张牌模板或训练模型。因此 MVP 不会猜测牌面；自动识牌接口已建立，收集目标 Windows 牌桌样本后再接入。

## Windows 源码运行

要求 Windows 10/11、Python 3.11。

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements_equity.txt
python poker_equity_assistant.py
```

首次启动后：

1. 点击“框选手牌区域”，拖动矩形，只包含自己的两张底牌；
2. 点击“框选公共牌区域”，只包含桌面中央最多五张公共牌；
3. 在下拉框中确认牌面；公共牌必须从左向右连续填写；
4. 设置对手人数。MVP 假设每个对手持有随机合法手牌；
5. 点击“计算胜率”。

配置保存在 Windows 用户配置目录，而不是安装目录。显示器布局、分辨率或 DPI 发生变化后，程序会要求重新框选。

## 结果定义

- **Win**：Hero 是唯一赢家的概率；
- **Tie**：Hero 与至少一名对手并列最佳牌的概率；
- **Loss**：Hero 未获胜的概率；
- **Equity**：Hero 所获底池份额的期望值；多人平局时按赢家数量分摊。

因此 `Win + Tie + Loss = 100%`，而 Equity 不一定等于 Win + Tie。

## 隐私与样本导出

“导出识别样本”只会写入：

- `hole_cards.png`；
- `community_cards.png`；
- `labels.json`（人工确认的牌、ROI 和显示器元数据）。

它不会保存整张屏幕。提交样本前仍应检查两个 ROI 是否包含账号、昵称或其他敏感信息。

## 自动识牌需要的样本

首版自动识牌限定一个固定扑克客户端、主题、牌面和窗口尺寸。请采集或导出：

- Preflop、Flop、Turn、River；
- 尽量覆盖 13 种点数和 4 种花色；
- 正常静态画面以及少量发牌动画/模糊画面；
- 记录 Windows DPI（100%、125% 或 150%）。

有了这些样本后，可配置固定双手牌卡槽、五个公共牌卡槽，并训练/验证点数 13 类与花色 4 类识别器。低置信度结果必须退回人工确认。

## 测试与 Windows 构建

```powershell
pytest -q poker/tests/equity_assistant
pyinstaller --clean --noconfirm poker/equity_assistant.spec
```

GitHub Actions 工作流 `.github/workflows/equity-assistant-win.yml` 会在 Windows Python 3.11 上执行专用测试、构建 one-folder 应用并上传 artifact。
