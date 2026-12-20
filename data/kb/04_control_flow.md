# 04 流程控制

> 来源：课程课件《第3章 流程控制》与通用 C++17 知识整理
> 标签：if-else, switch, for循环, while循环, do-while, break, continue, 循环边界, 死循环

## 分支：if/else 与 switch

`if` 的条件按“非零为真、零为假”判断，`else` 与最近的未配对 `if` 结合，嵌套时建议加花括号。`switch` 适合对整数或字符做多路分支：每个 `case` 末尾通常写 `break`，否则会继续执行后面的分支（贯穿，fallthrough）；`default` 处理其他情况。`switch` 的表达式必须是整型或枚举类型，不能直接用 `double` 或字符串。注意 `if (a = b)` 是赋值而非比较，容易让条件恒真或恒假。写分支前先列出所有可能情况，确认 `if` 与 `else` 的覆盖范围没有重叠或遗漏；`switch` 的每个分支也应有明确出口。

```cpp
switch (op) {
    case '+': result = a + b; break;
    case '-': result = a - b; break;
    default:  std::cout << "未知运算符\n"; break;
}
```

## 循环：for、while 与 do-while

`for (int i = 0; i < n; ++i)` 适合已知次数的循环，从 0 到 n-1 共 n 次；写成 `i <= n` 会多执行一次，遍历数组时还会越界。`while (cond)` 先判断后执行，适合次数未知的情况；`do { ... } while (cond);` 至少执行一次。循环变量要在循环体内或 `for` 的第三个表达式中更新，否则条件永远成立。C++17 中在 `for` 内定义的 `i` 只在该循环内可见，循环外使用会报未声明。写循环前先确定三件事：初值、继续条件、每轮如何更新；循环结束后变量的值往往等于“第一个不满足条件的值”，检查边界时很有用。

```cpp
for (int i = 0; i < n; ++i) sum += i;  // 0..n-1
int k = 0;
while (k < n) { ++k; }                 // 别忘了更新 k
```

## break 与 continue

`break` 立即结束当前一层的循环或 `switch`；`continue` 跳过本次循环剩余语句，直接进入下一次条件判断，`for` 中仍会执行 `++i`。嵌套循环中 `break` 只跳出最内层，若要同时退出两层，可用标志变量，或把内层循环封装成函数。`continue` 放在循环变量更新之前可能造成死循环：`while` 里手写 `i++` 时，若 `continue` 跳过了自增，循环就不再推进。使用 `continue` 后要检查每条路径是否仍能让控制变量变化。在嵌套循环中，`continue` 也只影响最内层循环。

```cpp
int i = 0;
while (i < n) {
    if (a[i] < 0) { ++i; continue; }  // 不能让 continue 跳过自增
    sum += a[i];
    ++i;
}
```

## 常见错误与诊断

循环边界差一（off-by-one）最典型：长度为 n 的数组下标是 0 到 n-1，循环却写成从 1 到 n，会漏掉 `a[0]` 或越界访问 `a[n]`。死循环常见于 `while (i < n)` 忘记 `++i`、`while (i < n);` 多写分号导致循环体为空，以及 `for` 循环体里把循环变量改回小值。`switch` 漏写 `break` 会贯穿到下一分支，产生多余输出。`if (a = b)` 可能收到警告 `suggest parentheses around assignment used as truth value`（赋值被当作真值），MSVC 为 C4706。程序超时（timeout）通常就是死循环的外在表现。发现少算或多算时，先把循环次数和下标打印出来对照，通常一眼就能看出边界问题。

```cpp
for (int i = 1; i <= n; ++i) sum += a[i];  // 错：漏 a[0]，且 a[n] 越界
```

## 修复建议与自测

先想清楚循环要处理哪些下标或次数，再选 `<` 还是 `<=`：遍历长度为 n 的数组用 `i = 0; i < n`。修死循环时检查所有能走到循环尾的路径是否都让控制变量变化；`for` 中避免在循环体里改循环变量。`switch` 每个分支补 `break`，确实需要贯穿时写注释说明。自测取边界：n=0、n=1、首元素、末元素、刚好满足条件和刚好不满足条件。若程序无输出且一直不结束，先打印循环变量与条件值。修改循环条件后，要重新检查循环体是否仍按预期执行。

```cpp
for (int i = 0; i < n; ++i) sum += a[i];   // 0..n-1
switch (op) {
    case '+': result = a + b; break;
    default:  break;
}
```
