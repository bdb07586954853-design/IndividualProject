# IndividualProject 代码学习说明

建议按一条购买记录的流向阅读代码。先看 CSV 怎样进入数据库，再看统计与图怎样读取数据库，最后看 Streamlit 表单怎样触发这些操作。列表推导式、函数参数、类、异常处理、参数化 SQL、邻接表和快速排序可结合课堂课件复习。下面重点解释这些概念在项目中的用法及所用的补充语法。

## 1. CSV 读入、校验和数量口径

`DataLoader.load` 从文件读取，`load_bytes` 用 `BytesIO` 把上传的字节当作文件流，再由 `TextIOWrapper` 解码文字。两者都调用 `_read` 做相同的列名和行宽检查。`utf-8-sig` 兼容带 BOM 的 CSV。加载时使用 `dtype="string"`，清洗器可以按原始文字检查空值和编号格式。 [数据加载](../supermarket/data_loader.py)

`DataCleaner.clean` 用 `itertuples(index=False, name=None)` 逐行取得普通元组。`enumerate(..., start=1)` 生成可写入拒绝表的记录序号。日期先用正则检查 `DD-MM-YYYY` 的形状，再用 `strptime` 检查日历有效性。`value_counts` 统计相同组合的出现次数，`nunique` 统计不同值的个数。 [数据清洗](../supermarket/data_cleaner.py)

同一会员同一天使用同一个篮 ID。清洗阶段保留重复行，入库时 `Counter` 按会员、日期、商品计数，将件数写入 `quantity`。例如同篮买两次牛奶，数据库有一条明细，购买量是两件。如果该篮也有面包，牛奶和面包的共现权重增加一次。 [数据库导入](../supermarket/basket_repository.py) · [共现图](../supermarket/item_graph.py)

## 2. 参数展开、类型标注和配置

- 函数定义里单独的 `*` 令后面的参数只能按名称传入，例如 `import_cleaned(cleaned, replace=True)`。`**filters` 在定义处收集筛选条件，在调用处把字典展开成命名参数。例如 `summary(**{"member_number": 1808})` 等价于 `summary(member_number=1808)`。元组中的 `*raw_fields` 则把原始字段逐个放入拒绝行。 [筛选](../supermarket/basket_repository.py) · [统计](../supermarket/basket_analytics.py) · [拒绝行](../supermarket/data_cleaner.py)
- `str | Path | None` 表示参数可接收字符串、路径或空值，`-> int` 表示预期返回整数。类型标注帮助人和编辑器读代码。运行时的约束由输入校验和数据库规则执行。例如 `validate_top_k` 检查 `type(top_k)` 是否恰好是 `int`，可以排除 Python 中也属于整数子类的布尔值。 [输入校验](../supermarket/input_validation.py) · [图参数校验](../supermarket/item_graph.py)
- `@dataclass(frozen=True)` 根据字段生成配置类的初始化方法，并阻止创建后重新赋值给字段。`tomllib` 读取 TOML，`Path` 的 `/` 运算拼接文件路径。项目以配置文件所在目录为基准解析相对路径，所以独立测试也能使用自己的配置和数据库。 [配置](../supermarket/config.py)

## 3. 数据库连接和查询

- `@contextmanager` 将带 `yield` 的函数变成可用于 `with` 的上下文管理器。`yield connection` 把连接交给调用者。退出时，内层 `with connection` 处理事务提交或回滚，外层 `closing` 负责关闭连接。写入时的 `BEGIN IMMEDIATE` 先获取写事务，外键检查在每个连接上启用。 [数据库连接](../supermarket/database.py)
- `select_baskets_sql` 返回 SQL 和参数列表。代码选择固定的条件片段，再用 `?` 加参数列表绑定输入值。`WITH selected AS (...)` 给筛选后的篮集合命名，方便查询明细或进一步聚合。商品条件用 `EXISTS` 判断篮中是否有该商品，所以一旦匹配，明细仍包含这个篮里的其他商品。 [筛选查询](../supermarket/basket_repository.py) · [聚合查询](../supermarket/basket_analytics.py)
- 建表的 `STRICT`、主键、外键和 `CHECK` 约束负责守住数据结构。展示用的 `basket_id` 是生成列，数据库以内部 `transaction_id` 关联明细。`RETURNING basket_id` 让新增或修改篮的语句直接取回当前 ID。对件数进行修改时，代码在提交前尝试汇总数量，溢出便触发回滚。 [建表 SQL](../supermarket/schema.sql) · [写入逻辑](../supermarket/basket_repository.py)

## 4. 图和排序

邻接表的结构是 `{商品: {相邻商品: 共同出现的篮数}}`。`dict.fromkeys(items)` 按首次出现顺序去重，`setdefault` 在需要时创建空的邻居字典。每对不同商品在同一个篮中只计一次，边权写入两个方向。`common_pairs` 通过 `first < second` 将一条无向边只列出一次。 [图结构](../supermarket/item_graph.py)

`key=lambda row: (-row[1], row[0])` 为排序提供元组键。把次数取负作为第一排序键，使共现次数越多越靠前。同分时比较商品名。快速排序比较 `value_key` 和 `pivot_key`，将元素分成小于、等于和大于三部分。`pending` 是后进先出的栈，右分区先入栈，所以左分区先处理。排序完成后，`[:top_k]` 取前 K 项。 [推荐排序键](../supermarket/item_graph.py) · [Quick Sort](../supermarket/sorting.py)

## 5. Streamlit、导出和测试

- Streamlit 交互会重新执行页面脚本。页面字典中的 `lambda` 和 CRUD 的内部函数把操作延迟到选择页面或提交表单时执行。`session_state` 保存预览和最近筛选，成功写入后 `st.rerun()` 重新读取结果。覆盖导入成功后更新表单标识，使下次覆盖需要重新确认。 [页面入口](../app.py) · [导入表单](../supermarket/dashboard_pages.py) · [写入处理](../supermarket/dashboard_common.py)
- `StringIO` 暂存 CSV 文字，编码后用于保存和下载。列表推导式收集一行的字段，外层生成器表达式按需交给 CSV 写入器。可被电子表格解读为公式的文本加单引号前缀。Matplotlib 用 `Figure` 创建图，`BytesIO` 暂存生成的 PNG 字节。 [导出](../supermarket/report_exporter.py) · [图表](../supermarket/visualisation.py)
- 活动日志用 `Lock` 保护写入，用 `deque(..., maxlen=limit)` 读取最近几条记录。`AppTest` 可以操作 Streamlit 控件并检查渲染结果。测试用 `TemporaryDirectory` 和 `patch.dict` 指向独立配置及数据库，退出测试时清理临时目录并恢复环境变量。 [日志](../supermarket/activity_logger.py) · [界面测试](../tests/test_dashboard.py)

## 先理解这三个问题

1. 同一个篮重复购买一个商品时，为什么 CSV 有两行、数据库可以只有一条明细、共现权重只加一次。
2. 输入商品名筛选时，`EXISTS` 怎样选中整篮，以及 `?` 怎样绑定而不拼接输入值。
3. 提交覆盖导入后，事务失败怎样回滚，成功时怎样重置确认并刷新页面。
