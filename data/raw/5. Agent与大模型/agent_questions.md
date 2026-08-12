# AI Agent (智能体) 技术面试题库

本题库收录了当前大模型智能体（LLM Agent）开发、设计与工程落地中的高频核心面试题，涵盖规划、记忆、工具使用、多智能体协同及评估可观测性等模块。

---

## 一、 AI Agent 核心架构与概念

### 1. 什么是 AI Agent？它与普通的 LLM Chatbot（对话机器人）有什么本质区别？

**标准答案：**
- **LLM Chatbot（对话机器人）**：本质上是一个**开环系统（Open-loop System）**。它基于“一问一答（Request-Response）”模式，LLM 作为语言生成引擎，接收用户的 Input，直接输出 Output，其决策和操作流完全是由用户控制的。
- **AI Agent（智能体）**：是一个**闭环系统（Closed-loop System）**。它将大语言模型（LLM）作为核心“大脑”，并在此基础上集成了**规划（Planning）、记忆（Memory）、工具使用（Tool Use）和自主执行（Action）**四个核心组件。
- **本质区别**：
  1. **闭环决策与自主控制**：Agent 具有自主设定目标、拆解步骤并根据环境反馈（Observation）进行迭代纠错的能力。而 Chatbot 每次只处理单次生成。
  2. **环境感知与动作能力**：Agent 能够通过 API 或工具与物理/数字环境进行交互，改变外部状态，并根据状态变化调整下一步规划。
  3. **记忆闭环**：Agent 在运行过程中能够维护多层次记忆结构（如短期运行上下文、长期向量知识沉淀），而 Chatbot 的记忆仅依赖于有限的上下文窗口。

---

## 二、 规划与推理机制（Planning）

### 2. 详细对比 ReAct, CoT (Chain of Thought), ToT (Tree of Thoughts) 规划机制的异同与适用场景。

**标准答案：**

| 机制名称 | 核心原理 | 决策流特征 | 优点 | 缺点 / 局限性 | 适用场景 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CoT** (思维链) | 引导模型一步步思考：`Input -> Thought -> Output`。 | 单向线性决策（无外部环境交互）。 | 提升复杂逻辑推理（如数学、逻辑推理）的准确率。 | 无法获取外部最新信息，决策一旦偏离难以自主纠正。 | 纯静态的复杂计算、逻辑推导、代码生成。 |
| **ReAct** (推理与行动) | 将推理（Thought）与行动（Action/Observation）交替进行。 | 推理与动作闭环反馈流：`Thought -> Action -> Observation -> Thought`。 | 能实时获取外部知识纠偏，容错率高。 | 容易陷入死循环，调用次数多，首字延迟大，API 成本高。 | 需要调用工具（如搜索、数据库查询、API 执行）的复杂交互任务。 |
| **ToT** (思维树) | 在每一步生成多个思考分支，构建一棵思维决策树，结合 BFS/DFS 搜索算法进行评估和回溯。 | 树状分支搜索（支持回溯与剪枝）。 | 擅长全局最优解规划，能处理包含多个可行路径的复杂迷宫级决策。 | Token 开销呈指数级增长，运行速度极慢，工程落地难度大。 | 创意写作、数独求解、复杂算法路线规划。 |

#### ReAct 的 Re-Thinking 机制
ReAct 成功的核心在于它引入了外部 Observation 作为反馈机制。当 Observation 提示“API 返回格式错误”或“未找到相关结果”时，LLM 的下一个 Thought 会分析该错误，并自主修正 Action 中的参数（如修改搜索关键词、改用备用接口），从而形成自我纠偏（Self-Correction）的闭环。

---

## 三、 智能体记忆系统（Memory）

### 3. 如何设计一个高可靠的 Agent 记忆系统？短期记忆与长期记忆是如何在工程上实现的？

**标准答案：**
一个完整的 Agent 记忆系统应当模拟人类大脑的短期记忆和长期记忆，并设计**记忆沉淀（Memory Consolidation）**机制：

```mermaid
graph TD
    A[用户输入/环境反馈] --> B(Memory Manager)
    B --> C[短期记忆 Context Window]
    B --> D[长期记忆 Vector DB]
    C -->|记忆沉淀/总结归纳| D
    D -->|检索召回相关上下文| C
```

1. **短期记忆（Short-term Memory）**：
   - **概念**：智能体当前任务执行过程中的上下文，通常直接存储在模型的上下文窗口（Context Window）中。
   - **实现机制**：
     - **滑动窗口法（Sliding Window）**：仅保留最近 $N$ 轮对话。
     - **摘要汇总法（Summary Memory）**：利用一个后台的 LLM 周期性地对历史对话进行归纳压缩，将之前的详细对话替换为精简的“记忆摘要（Summary）”，腾出窗口。
     - **记忆选择性遗忘**：只保留对当前任务相关的核心实体与决策变量。
2. **长期记忆（Long-term Memory）**：
   - **概念**：智能体在过去任务中积累的经验、专业知识库或用户历史习惯，需要支持超长周期甚至持久化存储。
   - **实现机制**：
     - **向量检索（Semantic Search）**：通过 Embedding 模型将对话历史或知识块向量化，存入 Qdrant/Milvus 等向量数据库，在每次交互时基于当前 Query 进行余弦相似度检索，动态拼接回上下文。
     - **Key-Value 属性存储**：使用 Redis 或关系型数据库，结构化存储用户画像（如姓名、偏好设置、历史打分），通过硬编码 Key 直接提取。
3. **记忆沉淀与融合（Memory Consolidation）**：
   - 在后台启动异步任务，当短期会话结束后，调用大模型对整场对话的“痛点、教训、用户纠正过的内容”提取出结构化的 **Insights**（如 `用户在写代码时偏好使用 Java 21 语法`），并更新到长期向量数据库中，实现记忆的自我学习与成长。

---

## 四、 工具调用与 Function Calling

### 4. 在 Agent 调用外部工具时，常见有哪些失效场景？在工程上如何进行健壮性设计与兜底防御？

**标准答案：**
工具调用（Tool Use/Function Calling）是 Agent 与外界交互的桥梁，但在实际落地中，常遇到以下失效场景：

#### 常见失效场景：
1. **参数幻觉（Parameter Hallucination）**：大模型生成了符合 schema 格式但纯属虚构的参数值（如生成不存在的 ID），或者调用了未定义的函数名称。
2. **格式失效（Format Error）**：未按照指定的 JSON/XML 规范输出，夹带解释性文字（如 `Here is the tool call: { ... }`），导致解析器报错。
3. **工具执行异常（Execution Fail）**：外部 API 响应慢、超时、触发 429 频控，或工具发生逻辑崩溃。
4. **幻觉循环（Loop Trap）**：工具调用报错，Agent 不断重复尝试调用相同的错误参数，陷入死循环。

#### 工程健壮性与防御设计：
1. **输入输出的 Pydantic 强校验（Schema Validation）**：
   在解析 LLM 输出时，采用 `pydantic` 或 JSON Schema 验证器执行格式校验。一旦校验失败，不执行调用，而是将具体的“校验错误信息”作为 Observation 喂回给大模型，利用 ReAct 推理链让其修正后重新输出。
2. **Few-shot Prompt 与结构化引导**：
   在 System Prompt 中提供详尽的工具调用示例（Negative/Positive Cases），并使用类似 JSON Mode 或指定特殊分隔符（如 `<tool_call>...</tool_call>`）以提取纯净数据。
3. **后台频控与熔断器（Rate Limiting & Circuit Breaker）**：
   为工具执行逻辑配置超时机制，并限制单个任务的最大推理步数（如 `max_iterations = 10`），一旦超出直接熔断，进行人工交互（Human-in-the-loop）或优雅降级。
4. **重试机制（Self-Correction Prompting）**：
   当外部工具返回 Error（例如网络超时），捕获异常，并包装成“友好提示”：“系统网络繁忙，请尝试重新生成搜索词，或缩短请求范围”，防止模型由于盲目等待而直接挂起。

---

## 五、 多智能体系统（Multi-Agent System）

### 5. 单智能体（Single-Agent）与多智能体（Multi-Agent）相比，有哪些优劣势？请简述层级协同与对等协作模式。

**标准答案：**
- **单智能体系统（Single-Agent）**：
  - **优势**：架构简单，时延低，Token 开销小，状态管理容易。
  - **劣势**：随着任务复杂度及工具数量的提升，Prompt 变长，单模型容易发生**指令漂移（Instruction Drift）**，无法同时做好多项分工不同的专业性任务。
- **多智能体系统（Multi-Agent）**：
  - **优势**：将复杂任务拆解，各个 Agent 分工明确，可以针对不同角色配置不同的 System Prompt、工具集甚至不同尺寸的底座模型，**分治法（Divide and Conquer）**显著提升了最终决策质量。
  - **劣势**：多轮通信导致时延和费用成倍激增，可能发生智能体间的通信风暴或死锁，调试极其困难。

#### 多智能体协同模式：
1. **层级协同模式（Hierarchical Collaboration）**：
   - 设有一个**路由/主控智能体（Orchestrator / Router）**，负责任务的全局拆解与指派。
   - 多个**子智能体（Sub-Agents / Workers）**各自专职特定子任务，执行完毕后将结果汇总给 Orchestrator。
   - **适用场景**：大型软件开发团队（Product Manager Agent 拆单 -> Architect Agent 设计 -> Code Agent 开发 -> QA Agent 测试）。
2. **对等协作/链式模式（Peer-to-Peer / Sequential Chain）**：
   - 没有绝对的上下级，Agent 之间按照流水线或图状拓扑（DAG）进行消息传递。
   - 例如，Agent A（文案撰写）将初稿发给 Agent B（事实校验），校验完成后交给 Agent C（排版润色）。
   - **适用场景**：审核流、数据流清洗、多角度辩论（Debate Mode，通过两个 Agent 互相挑错来优化方案）。

---

## 六、 评估（Evaluation）与可观测性

### 6. Agent 决策路径极长且具有随机性，如何建立客观可靠的评估指标与监控体系？

**标准答案：**
传统的 RAG 评估（如 RAGAS）通常只需评估“检索片段”和“最终回答”。而 Agent 评估是一项**多阶段、长链路的系统性工程**：

#### 核心评估指标设计：
1. **任务最终完成率（Task Success Rate）**：是否达到了用户设定的终极目标（可通过测试脚本或 LLM-as-a-judge 校验结果状态）。
2. **工具调用召回率与准确率（Tool Selection Accuracy）**：在某一步中，Agent 是否选择了最合适的工具？参数生成是否完全正确？
3. **推理步数效率（Inference Efficiency）**：任务达成所需的平均 Iteration 步数。步数过长代表规划混乱。
4. **负反馈容错率（Resilience / Error Recovery）**：当遇到工具报错时，系统成功恢复并重构路径的概率。

#### 监控与可观测性体系（Observability）：
1. **Trace 追踪记录**：使用 OpenLLMetry、LangSmith 或 Phoenix 等可观测性工具，记录每一次 Agent 决策中所有的 LLM Calls、Tool Executions、Prompt Variables。将其串联成一颗**执行追踪树（Trace Tree）**。
2. **中间状态检查点（Checkpointing）**：在长循环中定期持久化 Agent State。一旦发生崩溃，可以从最近的 Checkpoint 重新热恢复启动，而不需要重新从头跑一遍全量大模型调用。
3. **人类兜底机制（Human-in-the-loop Checkpoint）**：对于涉及写盘、大额交易、发邮件等敏感的 Action，在触发前挂起任务并给人类发送 Approve 请求，保障系统运行安全。

---

## 七、 Model Context Protocol (MCP) 与标准化连接

### 7. 什么是 Anthropic 提出的 MCP (Model Context Protocol) 协议？它在 Agent 架构中解决了什么核心痛点？

**标准答案：**
- **核心痛点**：在传统的 Agent 架构中，每个应用程序都需要为不同的数据源（如 GitHub、Slack、本地数据库）手动编写自定义 API 集成；而模型提供商也需要针对不同的客户端编写专用接口。这种“点对点”的集成方式导致工具生态高度碎片化，维护成本极高。
- **什么是 MCP**：MCP 是一个开放的、基于 JSON-RPC 2.0 的双向通信协议，建立在客户端-服务器（Client-Server）架构之上。它建立了一条标准通道，让大模型可以通过统一协议安全地访问上下文、执行工具或获取数据。
- **协议三要素**：
  1. **Resources（资源）**：服务器向模型提供的只读数据（例如本地文件内容、API 返回的静态数据或数据库表结构）。
  2. **Prompts（提示词模板）**：预设的提示词模板，供客户端快捷加载和组装。
  3. **Tools（工具）**：可供模型执行的动作（如运行一段代码、发送一条 Slack 消息），由大模型决定调用参数并在服务器端运行，最后将执行结果返回。
- **架构优势**：
  - **解耦工具与模型**：Agent 客户端只需对接一个 MCP 协议，即可无缝加载任何符合 MCP 标准的第三方工具服务器（如 PostgreSQL MCP Server、Filesystem MCP Server）。
  - **安全性与沙箱隔离**：敏感的数据和执行逻辑驻留在 MCP Server 端，通过标准协议只暴露结果给 LLM，提供了更好的安全防线。

---

### 八、 Agentic RAG（智能体化检索增强生成）

#### 8. 传统 RAG 与 Agentic RAG 有何区别？在处理复杂的多步骤查询时，Agentic RAG 的工作流是怎样的？

**标准答案：**
- **本质区别**：
  - **传统 RAG**：是静态单次管线（Retrieve -> Read/Generate）。查询输入后，通过向量检索一次性拉取 $K$ 个文档，再由 LLM 一次性生成回答。对于复杂查询（如对比多个概念、长链推理），极易因为单次检索不全或检索噪声而失效。
  - **Agentic RAG**：是将 RAG 封装为 Agent 可调用的主动工具。Agent 能够自主决定**是否检索**、**如何检索**（如重写查询）、**检索几次**，并能够评估检索结果的质量，在发现信息不足时进行多轮迭代检索。
- **核心工作流（以 Adaptive RAG 为例）**：
  1. **查询路由（Query Routing）**：接收问题，分析是否需要知识检索。
  2. **主动式信息检索（Active Retrieval）**：将问题重写为多个检索词，并多路径发起并行搜索。
  3. **检索质量评估（Doc Grader）**：使用轻量 LLM 评估召回文档的“相关性（Relevance）”与“信息完整度”。
  4. **自我纠偏与补充检索（Self-Correction & Re-Query）**：如果评估结果判定关键信息缺失，Agent 会提取缺失的实体信息，重新组织 Query 发起二次检索。
  5. **生成与幻觉校验（Answer Grader）**：生成回答后，校验回答是否完全忠实于上下文（Grounding Test），确保无信息幻觉。

---

### 九、 大规模工具检索与动态加载

#### 9. 当 Agent 面临成百上千个可选工具（Tool/Function）时，如何避免上下文溢出和模型指令混乱？

**标准答案：**
- **痛点分析**：若将成百上千个工具的 JSON Schema 全部放入 Prompt 中，会导致：
  1. 上下文窗口暴涨，Token 成本成倍增加。
  2. 大模型容易产生**注意力涣散（Lost in the Middle）**或指令混淆，导致参数生成准确率暴跌。
- **技术解决方案：检索增强工具使用 (Retriever-Augmented Tool Use)**
  类似于 RAG 检索文档，我们不直接把所有工具暴露给 LLM，而是设计一个**两阶段动态工具加载系统**：
  1. **工具元数据索引（Tool Indexing）**：将每个工具的名称、功能描述（Description）以及参数摘要（Schema Summary）通过 Embedding 模型转化为向量，存入专门的向量数据库中。
  2. **第一阶段：工具初筛检索（Tool Retrieval）**：
     - 当接收到用户输入时，先提取语义特征，在工具向量库中检索 Top-$N$（例如 $N=5$）个语义最相关的候选工具。
     - 也可辅助使用基于规则/前缀/分类的硬路由，缩小范围。
  3. **第二阶段：动态装载与精排生成（Dynamic Binding）**：
     - 将初筛出来的 Top-$N$ 工具的完整 JSON Schema 动态拼装入当前对话的上下文 Prompt 中。
     - LLM 基于这 5 个候选工具做出最终的 Function Calling 决策。
- **优点**：极极地降低了单次调用的上下文大小，同时屏蔽了无关工具的噪声干扰，将工具选择精度提升至 95% 以上。

---

### 十、 多模态 Agent 与屏幕感知 (UI Grounding)

#### 10. 什么是多模态智能体（Multimodal Agent）？它是如何实现屏幕感知（UI Grounding）与自动化设备操作的？

**标准答案：**
- **定义**：多模态 Agent 能够同时接收文本、图像、视频甚至音频作为输入，能够理解视觉元素，并通过鼠标点击、键盘输入、系统滑屏等动作直接与图形用户界面（GUI）进行交互。
- **核心技术体系（屏幕自动化操作）**：
  1. **屏幕感知与定位（UI Grounding / Screen Parsing）**：
     - **截图输入**：Agent 周期性获取屏幕当前截图。
     - **目标定位（Bounding Box）**：通过 Vision LLM（如 GPT-4o、Gemini 1.5 Pro）直接在图片上标记元素像素坐标；或者使用物体检测模型（如 YOLO）或辅助技术（如 HTML DOM 树、Android Accessibility Node Info）辅助生成屏幕元素列表。
     - **视觉标记标注 (Set-of-Mark Prompting, SoM)**：在输入截图上，预先通过算法检测到可交互区域，并在每个区域上方贴上带有数字编号的半透明标签。大模型只需做出选择：“我需要点击带有编号 [14] 的按钮”，极大地降低了模型输出精准坐标像素的难度。
  2. **动作空间（Action Space）**：定义标准的系统操作指令，如 `click(x, y)`，`type(text)`，`scroll(direction)`。
  3. **运行闭环 (Execute-Observe Loop)**：
     - Vision-Agent 接收目标任务 -> 获取屏幕 SoM 截图 -> 推理出下一步 Action（例如点击编号 8 的输入框） -> 通过自动化驱动库（如 PyAutoGUI、Selenium）执行 -> 重新截图确认操作是否成功 -> 循环往复直到任务完成。

---

### 十一、 Agent 与 Workflow（工作流）的选型与融合

#### 11. Agent 和 Workflow（工作流）有什么区别？在实际生产中如何进行选型与融合？

**标准答案：**
- **核心区别：流程控制权归属不同**
  - **Workflow（工作流）**：**控制权在代码/开发者手中**。整个业务逻辑的分支（if-else）、执行顺序和跳转策略都是由硬编码提前定义好的，LLM 只是工作流中的一个执行节点（处理翻译、分类或摘要等）。
  - **Agent（智能体）**：**控制权在大模型（LLM）手中**。系统不预设固定的执行路径，仅提供工具集与终极目标，由 LLM 根据环境反馈（Observation）动态决定下一步该执行什么动作。
- **详细对比**：
  | 维度 | Workflow | Agent |
  | :--- | :--- | :--- |
  | **控制者** | 代码 / 开发者预设规则 | 大语言模型（LLM）自主决策 |
  | **确定性** | 极高（每次输入走相同分支结果一致） | 较低（存在随机性，需要兜底防偏离） |
  | **Token 消耗**| 较低（按步骤线性执行） | 较高（多轮 ReAct 推理循环，易膨胀） |
  | **适用场景** | 流程高度固定且规范的业务（如退款）| 开放式研究、多工具组合探索、异常处理 |
- **生产级融合方案（混合架构）**：
  在实际工业级生产中，几乎没有纯粹的 Agent。通常采用 **“Workflow 为骨架，Agent 为血肉”** 的架构。
  - 主链路使用 **Workflow** 保证稳定性与可控性。
  - 在遇到“未知分类问题”、“异常重试纠偏”、“复杂意图模糊查询”等高动态节点时，将控制权临时托管给 **Agent**，执行完毕后再回归主流程。这样既能利用大模型的灵活性，又控制了安全与成本。

---

### 十二、 Function Call (函数调用) 底层运行机制

#### 12. Function Call (函数调用) 的底层实现原理是怎样的？如果同时触发多个 Function Call 该如何处理？

**标准答案：**
- **底层运行机制（四步闭环）**：
  1. **声明工具（Define Tools）**：客户端将可用的函数及其名称、描述和参数约束（通常符合 JSON Schema）随 Prompt 一起序列化并发送给 LLM。
  2. **模型决策（Predict Call）**：LLM 本身**不执行**任何函数。它通过理解语义，判定当前任务需要使用某个工具，并在输出中停止生成自然语言，转而输出特定格式的 JSON 片段（如 `{"tool_calls": [{"name": "get_weather", "arguments": {"city": "北京"}}]}`, 包含唯一调用 ID）。
  3. **客户端执行（Client Execution）**：客户端代码解析出 JSON，匹配本地注册的对应 Python/JS 函数，传入参数并真正执行 API 请求或写库操作，获取执行结果（Observation）。
  4. **结果回传与生成（Feedback & Answer）**：客户端将执行结果包装成独立的 `tool` 角色消息（包含之前的调用 ID），重新追加到上下文并再次调用 LLM，LLM 结合 Observation 生成最终的自然语言答复。
- **并行函数调用（Parallel Tool Calls）处理**：
  现代 LLM（如 GPT-4o, DeepSeek-V3）支持在单次生成中同时输出多个工具调用（如一次性调用 `get_weather("北京")` 和 `get_weather("上海")`）。
  - **工程处理策略**：
    1. **多线程/协程并行执行**：客户端解析出多个 `tool_calls` 后，使用 `asyncio.gather` 或线程池并发调用，避免串行等待降低时延。
    2. **顺序合并返回**：待所有工具执行完毕后，将所有结果按对应的 ID 封装为多条 `tool` 消息，一次性作为新上下文发给大模型。
    3. **状态校验防御**：如果并行调用中某一个工具抛出严重异常，需在客户端决定是整体失败回滚，还是将局部异常作为 observation 传回给 LLM 触发其自我修正。

---

### 十三、 A2A (Agent-to-Agent) 与 MCP 协议

#### 13. 什么是 A2A (Agent-to-Agent) 通信协议？它和 MCP 协议有何关系与区别？

**标准答案：**
- **纵向与横向的分工**：
  - **MCP (Model Context Protocol)**：解决的是**纵向连接**，即 **“Agent ↔ 工具/数据”** 的连接。它统一了工具端、资源端与 LLM 的数据传输格式，使大模型可以直接作为客户端调用各类数据源。
  - **A2A (Agent-to-Agent)**：解决的是**横向连接**，即 **“Agent ↔ Agent”** 的协同。当不同框架（如 LangGraph 与 CrewAI）、不同主体部署的智能体需要跨越网络进行分工合作时，A2A 协议规范了它们之间的握手、任务指派与通信标准。
- **A2A 协议的核心要素**：
  1. **智能体名片（Agent Card）**：每个 Agent 需暴露一个结构化的元数据声明（JSON 格式），描述自身的专长标签、输入输出协议、网络端点（Endpoints）及访问凭证配置。
  2. **任务生命周期（Task Lifecycle）**：定义了标准化任务状态机（`CREATED` → `RUNNING` → `COMPLETED` / `FAILED`），用于主控 Agent 异步跟踪子 Agent 的执行进度。
  3. **消息与产物交互（Message & Artifact）**：协同过程中传递轻量 Message 进行沟通，任务结束时封装包含代码、PDF 或结构化数据的 **Artifact** 作为交付成果。
- **协作图景**：
  大模型应用架构中，编排智能体（Orchestrator）通过 **A2A 协议** 调度多个专业智能体，而每个子智能体在其内部分解步骤时，通过 **MCP 协议** 驱动其绑定的底层本地/云端工具。

---

### 十四、 企业级 Agent 成本与延迟优化

#### 14. 在企业级 Agent 落地中，如何优化 Token 消耗和端到端延迟？

**标准答案：**
- **优化 Token 消耗的策略**：
  1. **动态工具初筛（Tool Retrieval）**：不要将所有工具的 schema 全部塞进 system prompt。使用工具的向量索引（Embedding），根据当前 query 相似度召回 Top-5 常用工具动态绑入 Prompt。
  2. **上下文摘要压缩（Summary Consolidation）**：在长对话中，使用轻量小模型在后台异步将早期历史会话压缩为摘要（Summary），移出上下文窗口，仅保留最近 N 轮明细。
  3. **开启 Prompt Cache（提示词缓存）**：对固定不变的系统提示词（System Prompt）和大量工具定义使用支持 Prompt Cache 的 API 服务（如 Anthropic/DeepSeek），重复请求可直接命中缓存，节省 70% 以上的输入 Token 费用。
- **优化延迟（TTFT 与 E2E Latency）的策略**：
  1. **串行变并行**：在 ReAct 循环中，凡是不互相依赖的工具调用，全部使用 Python `asyncio` 实现异步并行调用。
  2. **小模型前置过滤/路由（Cascading Models）**：
     - 用小模型（如 GPT-4o-mini 或 7B 本地模型）执行 Query 分类和意图过滤。
     - 只有在识别出复杂规划或核心逻辑推理需求时，才路由给昂贵的大模型（如 Claude 3.5 Sonnet / DeepSeek-V3）。
  3. **语义缓存（Semantic Cache）**：对于常见的提问与工具调用路径，将 Query 向量化在本地缓存中匹配。若相似度大于 0.95，则直接提取缓存中的 Tool Args 或最终回答，绕过大模型生成，将延迟从秒级降至毫秒级。
  4. **流式分块输出（Streaming / SSE）**：前端启用服务器发送事件（SSE）实现 token 级流式回显，降低用户感知的首字时间（TTFT）。
