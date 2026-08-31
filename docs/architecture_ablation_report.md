# V5.9 BLaIR 架构消融与交付决策报告

生成日期：2026-08-31

基线：V5.9（commit `c323d11`）

受控变量：仅移除 BLaIR 模型、tokenizer、query embedding、dense 商品缓存和 dense candidate branch。

## 技术摘要

推荐将 **V5.9-no-dense 作为当前默认交付架构**，同时保留原始 V5.9 作为“评委明确允许大型离线资产交付”时的高分备选。

理由是：no-dense 的 TechnicalScore 仅下降 `0.004584`，低于预设的 `0.01` 轻量化阈值；HitRate@10 保持 `0.990`，两个版本没有任何 hit gained/lost。代价主要是 MRR 下降 `0.017947`，尤其体现在 Browsing。换来的收益是官方 200-session evaluator 在 CPU 上快 `2.38×`、峰值工作集减少 `948.6 MiB`、启动快 `4.45×`，并完全移除 `656.271 MB` 的 dense 增量资产及其交付风险。

本次没有覆盖 `starter/agent.py`：V5.9 仍是可复现的 public-score 冠军；严格 no-dense 版本保存在 `experiments/v59_no_dense/agent.py`。这是为了同时保留分数冠军和交付候选，避免不可逆覆盖。

## C. V5.9-no-dense 严格消融

### 总体指标

| 指标 | V5.9 | V5.9-no-dense | no-dense − V5.9 | 判断 |
|---|---:|---:|---:|---|
| HitRate@10 | 0.990000 | 0.990000 | 0.000000 | 相同 |
| MRR | 0.781929 | 0.763982 | -0.017947 | BLaIR 更好 |
| MTTC | 2.750 | 2.710 | -0.040 | no-dense 更好 |
| Efficiency | 0.8250 | 0.8290 | +0.0040 | no-dense 更好 |
| TechnicalScore | 0.894579 | 0.889995 | **-0.004584** | 小于 0.01 阈值 |

### Scenario 指标

| Scenario | Hit V5.9 | Hit no-dense | Δ Hit | MRR V5.9 | MRR no-dense | Δ MRR | MTTC V5.9 | MTTC no-dense | Δ MTTC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Boundary | 1.0000 | 1.0000 | 0.0000 | 0.795000 | 0.789286 | -0.005714 | 3.000 | 3.100 | +0.100 |
| Browsing | 1.0000 | 1.0000 | 0.0000 | 0.768884 | 0.735119 | **-0.033765** | 2.525 | 2.475 | -0.050 |
| Buying | 0.9875 | 0.9875 | 0.0000 | 0.766354 | 0.765551 | -0.000803 | 2.400 | 2.350 | -0.050 |
| Intent Override | 0.966667 | 0.966667 | 0.000000 | 0.853889 | 0.828333 | **-0.025556** | 4.200 | 4.166667 | -0.033333 |

### Session-level 对比

这里的“ranking improved/worsened”和“hit turn earlier/later”均以 no-dense 相对 V5.9 为方向。

| 变化 | Session 数 |
|---|---:|
| Hit lost | 0 |
| Hit gained | 0 |
| Both miss | 2 |
| Ranking improved | 30 |
| Ranking worsened | 29 |
| Ranking unchanged | 139 |
| Hit turn earlier | 21 |
| Hit turn later | 13 |
| Hit turn unchanged | 164 |

| Scenario | no-dense 排名改善 | no-dense 排名变差（BLaIR 帮助） | no-dense 更早命中 | no-dense 更晚命中 |
|---|---:|---:|---:|---:|
| Boundary | 2 | 3 | 1 | 2 |
| Browsing | 13 | 16 | 11 | 7 |
| Buying | 13 | 8 | 8 | 4 |
| Intent Override | 2 | 2 | 1 | 0 |

BLaIR 没有改变 200 个 public session 的命中集合。它对 29 个成功 session 的最终 rank 有正作用，对 30 个有负作用；净 MRR 收益主要来自改善幅度而非改善次数。Browsing 最依赖 BLaIR：16 个 Browsing session 因移除 dense 而降级，scenario MRR 下降 `0.033765`。Intent Override 的 MRR 也下降 `0.025556`。Buying 基本不依赖 dense，MRR 仅下降 `0.000803`。

## D. CPU 性能基准

测试环境为 Windows、Python 3.11.16、`torch 2.13.0+cpu`。V5.9 运行时确认 `torch.cuda.is_available() == False`、device count 为 0，并设置 `CUDA_VISIBLE_DEVICES=-1`；no-dense 进程没有导入 torch。因此这些数据是真实 CPU-only 结果，不是误用 GPU 的测量。

| 指标 | V5.9 | V5.9-no-dense | 变化 |
|---|---:|---:|---:|
| Python module import | 9.237 s | 0.035 s | -99.6% |
| Agent initialization | 5.689 s | 3.320 s | 1.71× 更快 |
| Import + Agent initialization | 14.926 s | 3.355 s | **4.45× 更快** |
| First respond | 587.2 ms | 68.0 ms | **8.63× 更快** |
| Mean respond | 114.1 ms | 50.9 ms | 2.24× 更快 |
| P50 respond | 107.3 ms | 48.7 ms | 2.20× 更快 |
| P95 respond | 208.8 ms | 112.2 ms | 1.86× 更快 |
| 官方 200-session evaluator runtime | 77.84 s | 32.64 s | **2.38× 更快；-58.1%** |
| Peak working set | 1,286.3 MiB | 337.7 MiB | **-948.6 MiB；-73.7%** |
| Dense 模型/资产增量 | 625.869 MiB | 0 | **-625.869 MiB** |

Respond latency 来自对官方 evaluator 中每次真实 `respond()` 调用的代理计时；完整 runtime 和 peak working set 来自未插桩 evaluator 的独立进程测量。峰值工作集以约 50 ms 周期轮询 Windows 进程计数器，因此是可靠的工程近似值，但极短瞬时峰值仍可能被漏采。

## E. BLaIR 离线包验证

离线测试包位于 `submission/`，Agent 通过 `Path(__file__)` 解析相对资产路径；tokenizer/model 均使用 `local_files_only=True`。资产 manifest 固定了 Hugging Face revision、字节数和 SHA-256。

测试条件：

- 新建空 `HF_HOME` 和 `HUGGINGFACE_HUB_CACHE`；
- `HF_HUB_OFFLINE=1`；
- `TRANSFORMERS_OFFLINE=1`；
- HTTP/HTTPS proxy 指向不可用本地端口，避免意外联网；
- `CUDA_VISIBLE_DEVICES=-1`；
- 全新 Python process。

结果：

- Fresh-process Agent initialize：成功；
- Fresh-process `respond()`：成功并返回 10 个 recommendation；
- 测试后空 HF cache 文件数：0；
- 完整官方 evaluator：成功；
- 离线 bundle 的 `results.json` 与原始 V5.9 逐字节 SHA-256 一致。

因此，**只要全部 656.271 MB dense 资产能随提交物到达评测机，V5.9 可以完全离线运行且不依赖用户级 Hugging Face cache**。

Dense 资产构成：

| 资产 | 大小 |
|---|---:|
| BLaIR model directory | 501.971 MB |
| Product embeddings | 153.600 MB |
| Product ASIN mapping | 0.700 MB |
| 合计 | **656.271 MB / 625.869 MiB** |

## F. 交付风险

本地 participant kit 只明确允许“small local config files”和“lightweight local assets”，并声明评委可能施加 CPU、内存、超时和断网限制；它没有承诺为 submission 下载 Git LFS 或 GitHub Release 资产。

GitHub 普通 Git 会阻止大于 100 MiB 的单文件，因此 `model.safetensors` 和 embedding 都不能作为普通 blob 提交。Git LFS 使用 pointer 文件，平台单文件上限足够容纳这些资产，但 clone 端必须具有 LFS 支持并成功取得真实对象；没有 Git LFS 的协作者只会得到 pointer。Release 单资产小于 2 GiB，也能容纳本包，但评测流程必须显式下载它。参考：[GitHub large-file limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github?platform=windows&ref=rahul-nath)、[Git LFS limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage?apiVersion=2022-11-28)、[Git LFS collaboration behavior](https://docs.github.com/en/repositories/working-with-files/managing-large-files/collaboration-with-git-large-file-storage?apiVersion=2022-11-28)、[GitHub Release asset limits](https://docs.github.com/en/enterprise-cloud@latest/repositories/releasing-projects-on-github/about-releases)。

| 方式 | 评委额外下载 | 网络依赖 | Fresh clone 自动可用 | 资产规模 | 风险判断 |
|---|---|---|---|---:|---|
| 普通 Git | 不适用 | 不适用 | 否 | 两个文件 >100 MiB | **不可行** |
| Git LFS | 通常需要 LFS checkout | 通常需要 | 仅在 LFS 已安装、对象可访问时 | 656.271 MB | **UNKNOWN / DELIVERY RISK** |
| GitHub Release asset | 需要显式下载/解包 | 是 | 否 | 656.271 MB | **UNKNOWN / HIGH DELIVERY RISK** |
| 直接 submission bundle | 若平台接受 bundle 则不需要 | 否 | 不是 Git clone；bundle 自包含 | 656.271 MB | 离线技术验证通过，但大小是否被接受 **UNKNOWN** |
| 完全移除 BLaIR | 不需要 | 否 | 是 | 0 dense 增量 | **最低风险** |

仓库的 `submission/.gitignore` 故意忽略两个大文件，防止误提交。也就是说，当前普通 fresh clone 只包含离线加载代码、配置、manifest 和小文件，**不构成完整 BLaIR bundle**。

## G. 架构决策

### 选择

在当前已知规则下，选择 **Candidate B：V5.9-no-dense** 作为默认 final-delivery 架构。

| 决策维度 | Candidate A：V5.9 + BLaIR | Candidate B：no-dense |
|---|---|---|
| Public TechnicalScore | **0.894579** | 0.889995 |
| Public HitRate@10 | 0.990 | 0.990 |
| Public MRR | **0.781929** | 0.763982 |
| Public MTTC | 2.750 | **2.710** |
| Private 泛化预期 | Semantic ranking 可能帮助模糊查询；public 未增加任何 hit | BM25/澄清/重排主体已保留；Buying 几乎无损 |
| CPU runtime | 77.84 s | **32.64 s** |
| Peak RAM | 1,286.3 MiB | **337.7 MiB** |
| Startup | 14.93 s | **3.35 s** |
| Dense 资产 | 656.271 MB | **0** |
| Offline reproducibility | 资产齐全时已验证 | **天然离线** |
| Submission complexity | 高；交付机制未确认 | **低** |

这个选择遵循预设规则：score loss `0.004584 <= 0.01`，应强烈考虑轻量版。更关键的是，本次 score loss 没有来自 recall，两个版本命中同一批 198/200 sessions；它只是用 2.30% 的相对 MRR 损失换取显著运行和交付确定性。

### 条件性备选

如果组织方书面确认以下三点，则可以重新选择 Candidate A：

1. 允许直接上传或自动 materialize 约 656 MB 本地资产；
2. final evaluator 的峰值 RAM 和超时预算可容纳约 1.3 GiB / 当前 CPU runtime；
3. 评测前不需要由 Agent 自行联网下载资产。

在没有这些确认时，Git LFS 和 Release 都不能被视为可复现交付方案。

## 方法、局限与稳健性

- 两个版本都在相同 Python/CPU 环境和完整 200-session public set 上运行；no-dense 只改变一个主要因素。
- 官方 evaluator、catalog、public set 和 scoring logic 均未修改。
- Session-level 对比按相同 `sample_id` 配对，显式统计零个 hit gained 和零个 hit lost。
- Public set 仅有 200 sessions；“BLaIR 没有 recall 收益”不能证明 private 800 sessions 也没有。特别是 Browsing 的 MRR 差异提示 semantic retrieval 仍可能在隐藏分布上更有价值。
- Runtime 是单机单次完整测量，未给出跨进程置信区间；但差距远大于常见测量噪声。
- Peak RAM 是 Windows 工作集近似，不等同于容器 RSS 限额或 GPU memory。
- 本报告不根据两个已知 miss 扩大 candidate pool，也没有任何 sample-specific 规则。

## 下一步

在进入 MRR-focused optimization 前，应先把 no-dense 作为新的受控基线复跑一次干净提交预演。随后只研究约 31 个 rank4-10 session 的通用 ranking pattern，优先测试不增加大型模型资产的轻量 reranking；每轮仍坚持单因素、完整 evaluator、session-level keep/reject。

## 可继续回答的问题

- 组织方的 submission 总大小、单文件大小、Git LFS 和解包流程是否有书面限制？
- Private evaluator 的 RAM 和单次任务 timeout 是多少？
- 是否允许将 embedding 压缩/量化为明显更小的合法本地资产？
- no-dense 的 MRR 能否通过只使用 catalog metadata 的轻量 ranker 恢复，而不重新引入 BLaIR？

## 可复现产物

- Strict ablation Agent：`experiments/v59_no_dense/agent.py`
- Session comparator：`tools/compare_results.py`
- CPU benchmark：`tools/benchmark_agent.py`
- Exact evaluator/RAM benchmark：`tools/measure_evaluator.ps1`
- Offline smoke test：`tools/offline_bundle_smoke.py`
- Offline BLaIR loader/package manifest：`submission/`
- 完整运行结果与 benchmark JSON：保存在本地、未提交的实验产物目录中。
