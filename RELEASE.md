# DeepSeek V4.1 Flash 推理加速 · AMD GPU · v1.0.0 发布说明

[![简体中文](docs/tabs/zh-current.svg)](RELEASE.md) [![English](docs/tabs/en.svg)](RELEASE.en.md)

[**在线文档 · 同页切换语言 ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#zh/release) · [下载 ZIP](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/DeepSeek-V4.1-Flash-AMD-MIT.zip) · [SHA-256](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/SHA256SUMS) · [发布页](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/tag/v1.0.0) · [高清性能图](docs/throughput.svg) · [MIT 许可证](LICENSE)

本项目基于 Project Maya 和 DSpark，为 AMD GPU 优化 DeepSeek V4.1 Flash 推理。在一张 32 GiB Radeon PRO W6800、双路 Xeon E5-2698B v3 和 247 GiB 系统内存上，我们实测了 DeepSeek V4.1 Flash 1214 `Maya-M-IQ3_XXS` 与 DSpark XS2。

日常混合使用选 `dynamic --mixed`。服务根据实际专家路由调整显存缓存和草稿验证阈值，小说与代码之间切换无需重载。固定用途可选 `novel` 或 `code`，将对应的高频专家保留在显存里。

| 解码速度（tok/s） | 原版 Maya 1.2.35 | 动态通用 | 静态专精 |
|---|---:|---:|---:|
| 小说 | 24.83 | **28.21**（+13.62%） | **30.91**（+24.49%） |
| 代码 | 31.69 | **37.11**（+17.09%） | **41.47**（+30.87%） |

每项增幅都以未经本项目修改的 Maya 为基线，保留上游原生加速。两类任务各 7 题、每题 2 个种子，以总生成量除以总解码时间，排除加载、预热和提示处理。动态版先跑小说再跑代码并保留缓存，原版和静态版分任务加载。测试使用短提示，不能据此判断长上下文速度或输出质量。

从[项目首页](README.md)开始安装，查看[基准测试与复现](BENCHMARK.md)或[AMD 显卡适配指南](AMD.md)。只有 W6800 做过完整模型测试。W7800 和 MI50 对应的 `gfx1100` 和 `gfx906` 已通过交叉编译和配置检查。

本项目新增内容采用 MIT 许可证。感谢 Project Maya、Strata 及其贡献者。压缩包包含补丁、专家表、工具、测试和逐题计时。模型权重和推理运行环境需另行准备。
