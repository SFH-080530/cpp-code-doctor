# C++ 案例数据集规范（20 个）

本数据集用于《基于 C++ 知识的代码修改和学习助手》的自动评测与人工评估。所有案例必须：

1. 使用标准 C++17，只包含标准库头文件（不使用 `bits/stdc++.h`、平台 API、第三方库）。
2. 单文件、带 `main()`、通过标准输入读取、通过标准输出给出结果；输出不要依赖中文编码。
3. 每个案例只包含一个主要缺陷（便于诊断与归因），但可以影响多个测试点。
4. buggy_code 要么编译失败，要么编译成功但至少一个测试失败；不能“编译且全过”。
5. reference_fix 必须编译成功，并通过全部测试（至少 2 个测试，建议 3 个，含边界）。
6. 测试必须确定、无未定义行为（不要依赖越界写、未初始化值、随机地址、浮点误差）。
7. 避免与平台相关的行为（如 `sizeof` 指针差异、MSVC 与 g++ 不同的扩展）。
8. 代码风格接近本科 C++ 课程作业，注释简洁；不要直接复制教材原题。
9. 所有说明文字使用中文；代码标识符用英文。

## 字段

`data/cases/cases.json` 为数组，每个对象包含：

| 字段 | 类型 | 说明 |
|---|---|---|
| id | string | `cpp-01` … `cpp-20`，唯一 |
| title | string | 简短中文标题，如“循环少算最后一个数” |
| category | string | 七类之一：`编译与语法`、`数据类型与表达式`、`流程控制`、`函数与递归`、`数组指针与内存`、`结构体与位运算`、`STL与字符串` |
| difficulty | string | `入门` / `进阶` / `挑战` |
| description | string | 题目要求 1–2 句，说明程序应完成什么；不直接泄露 bug |
| bug_type | string | 缺陷类型，如“缺少分号”“整数除法”“悬空引用” |
| buggy_code | string | 含缺陷的完整 C++ 源码 |
| reference_fix | string | 修复后的完整 C++ 源码（最小修改原则） |
| tests | array | 至少 2 个：`{name, stdin, expected_stdout}` |
| knowledge_doc | string | 对应知识库文件名（不带 `.md`），如 `05_functions` |
| focus_knowledge | array[string] | 2–4 个知识点 |
| hint | string | 一句调试提示（可选，但建议提供） |
| source | string | 来源说明，如“原创改编自课程第5章数组练习” |

## 类别与数量

| 类别 | 数量 | 建议主题（每个案例只选一个主要缺陷） |
|---|---:|---|
| 编译与语法 | 4 | 缺分号；未声明标识符/拼写错误；类型不匹配（如 int 与 string 相加）；函数声明与定义/默认参数不一致 |
| 数据类型与表达式 | 3 | 整数除法丢小数；`=` 与 `==` 混用；运算符优先级/类型转换（如 `1/2` 或 `char` 参与运算） |
| 流程控制 | 3 | 循环边界差一（少算/多算）；循环变量未更新导致死循环（使用超时测试）；`switch` 缺少 `break` |
| 函数与递归 | 3 | 值传递修改无效（应为引用/指针）；递归终止条件错误；函数返回值/累加逻辑错误 |
| 数组指针与内存 | 3 | 数组下标从 0 开始但循环从 1 开始；指针参数未解引用或交换失败；空指针解引用（修复为判空/分配） |
| 结构体与位运算 | 2 | 结构体成员比较/访问错误；位运算优先级或 `&`/`&&` 混用（如判断偶数） |
| STL与字符串 | 2 | `vector::at` 循环边界越界；`cin >>` 后接 `getline` 读到空串（或 `string` 比较/遍历错误） |

> 提示：`knowledge_doc` 必须与知识库实际文件名一致。知识库规划见 `docs/knowledge_base_plan.md`（若尚未创建，可先使用以下命名：`01_program_basics`、`02_types_operators`、`03_io_format`、`04_control_flow`、`05_functions`、`06_recursion`、`07_arrays_strings`、`08_pointers_references`、`09_memory`、`10_struct_bitwise`、`11_stl`、`12_classes`、`13_compile_errors`、`14_runtime_debug`、`15_minimal_fix`）。

## 验证

生成后运行：

```powershell
python scripts/check_cases.py
```

要求输出 `ALL CASES VALIDATED`。检查会：
- 校验字段；
- 编译并运行 reference_fix，必须全部测试通过；
- 编译并运行 buggy_code，必须失败（编译失败或测试未全过）。

同时把验证结果写入 `data/cases/verification_report.json`，便于写入报告。

## 写作注意

- `description` 只描述目标，不提示“第几行少了分号”等答案。
- 测试用例要覆盖典型输入和边界；尤其注意循环边界、空输入、单个元素、负数等。
- 修复必须尽量小：只改导致缺陷的几行，不重写整个程序；这样便于评估“最小修改性”。
- 不要包含 `system()`、`popen()`、`fork()`、`socket()`、`windows.h` 等被安全扫描禁止的调用。
- 输出格式统一，例如整数后换行 `std::cout << ans << "\n";`。
