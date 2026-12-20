# 03 输入输出与格式化

> 来源：课程课件《第2章 基本语法》与通用 C++17 知识整理
> 标签：cin, cout, getline, 换行符, 输入失败, setprecision, iomanip, 格式化输出

## 标准输入输出基础

`std::cin >> x` 从标准输入读取一个值并跳过前导空白，`std::cout << x` 输出值。`>>` 可以连续使用，如 `std::cin >> n >> m;`，它按目标类型解析，遇到不匹配的字符会进入失败状态。`std::endl` 输出换行并刷新缓冲区，`'\n'` 只换行；循环中大量输出时用 `'\n'` 更高效。读取前可以检查 `if (!(std::cin >> n))`，发现输入格式不符；作业通常假定输入合法，但健壮的程序应处理失败。使用 `cin`、`cout` 需要 `#include <iostream>`。输出多个数据时注意题目要求的空格和换行；连续读入多组数据时，通常用循环控制读取次数，并在每次读取后检查是否成功。

```cpp
int a, b;
std::cin >> a >> b;
std::cout << a + b << '\n';
```

## getline 与换行符

`std::getline(std::cin, s)` 读取一整行（不含换行符），适合含空格的字符串。`std::cin >> n` 只取走数字，行尾的换行符仍留在缓冲区，紧接着的 `getline` 会立刻读到空串，看起来“什么都没读”。修复是在两者之间清掉换行（需 `<limits>`）：`std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');`。若输入本来就有空行，`getline` 返回空串是合法数据，不能一律当成读取失败，是否跳过要看题目要求。多组数据时每组都要按“先读整数、再清换行、再读整行”的顺序处理，否则残留字符会污染下一组输入。

```cpp
int n; std::string s;
std::cin >> n;
std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
std::getline(std::cin, s);  // 现在能读到完整一行
```

## 格式化输出

浮点数默认按有效数字输出，可能只显示 6 位。`<iomanip>` 的 `std::fixed` 与 `std::setprecision(2)` 可固定两位小数；`std::setw(5)` 设置下一次输出的最小宽度，`std::setfill('0')` 设置填充字符，`std::left`/`std::right` 控制对齐。注意：不配合 `fixed` 时，`setprecision` 表示有效数字位数，含义不同；格式化状态会持续生效，而 `setw` 只对下一次输出有效，需要时记得恢复默认设置。输出金额、成绩时先确定题目要几位小数，再选择格式化方式，不要依赖默认输出。表格输出时每个字段前都要重新设置 `setw`，否则只有首项按宽度显示。

```cpp
std::cout << std::fixed << std::setprecision(2) << 3.14159 << '\n'; // 3.14
std::cout << std::setw(5) << std::setfill('0') << 42 << '\n';      // 00042
```

## 常见错误与诊断

“`cin >>` 后接 `getline` 读到空串”是最常见的输入问题：现象是字符串为空、后续循环少读一次，原因不是 `getline` 坏了，而是前一次读取留下的换行符。`cin >>` 读取失败后流进入失败状态，后续读取都会失败，可用 `cin.clear()` 清除状态、再用 `ignore` 清理缓冲区。`getline` 的第二个参数必须是 `std::string`，传 `int` 会报 `no matching function for call to 'getline(std::istream&, int&)'`（“没有匹配的 getline 重载”）；忘记 `<string>` 也可能导致未声明错误。输入格式与题目不一致会造成数据错位，打印每个读到的变量即可定位。

```cpp
int n; std::string s;
std::cin >> n;
std::getline(std::cin, s);  // 错：s 通常为空串
```

## 修复建议与自测

读整数后要读整行，先 `cin.ignore(numeric_limits<streamsize>::max(), '\n')` 再 `getline`；若一行可能为空，按题目要求决定是否跳过空行，不要盲目循环跳过。格式化输出先写 `fixed` 再写 `setprecision`，并与样例核对小数位数、四舍五入结果。自测覆盖普通行、带空格的行、含空行、多组数据、输入结束等情况。调试时读取后打印 `s.size()`，或把字符串放在方括号中输出，能直观看出是否为空。若输出与样例只差一个换行或空格，也会被判错，可用文本比较工具逐字符核对。

```cpp
int n; std::string s;
std::cin >> n;
std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
std::getline(std::cin, s);   // 不再读到空串
std::cout << std::fixed << std::setprecision(2) << 3.14159 << '\n';
```
