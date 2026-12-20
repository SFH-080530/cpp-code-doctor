# 13 常见编译错误速查

> 来源：课程第1–6章常见编译错误与通用 C++17 调试经验
> 标签：编译错误, 缺分号, 未声明标识符, 类型不匹配, 无匹配函数, 重复定义, 括号不匹配, 中文标点

## 读报错：从第一条开始

编译器报错通常形如 `main.cpp:12:5: error: ...`，依次是文件、行号、列号和错误信息；`warning` 是警告，不阻止生成程序，但常指向隐患。一条语法错误会引起连锁报错，例如漏分号后，下一行可能连续报“未声明”“缺少类型”；因此每次只修**第一条** error，修完立刻重新编译。GCC/Clang 与 MSVC 措辞不同但含义相近，GCC 的 `error:` 对应 MSVC 的 `error Cxxxx`。看不懂英文时，先抓错误关键词和行号，不要从最后一条开始改。报错很多时先处理最上面一条，因为后面的错误可能是编译器被前文错误带偏后产生的。

```cpp
int main() {
    int a = 1
    return a;   // 报错行可能在这里：expected ';' before 'return'
}
```

## 语法与标点类错误

漏写分号最常见：GCC 报 `error: expected ';' before ...`（如 `expected ';' before 'return'`，意为“在 return 前缺少分号”），MSVC 报 C2143 `syntax error: missing ';' before ...`。括号不匹配包括圆括号、花括号、方括号，常见报错 `expected '}' at end of input`（“输入结束时缺少 }”）或 `expected ')' before ...`；报错行往往只是受影响的位置，真正缺括号的地方在更前面。中文全角标点（`；`、`，`、`（`）不是合法 C++ 符号：MSVC 可能报 C3688（无效的文本后缀）或 C2143，GCC 可能报 `stray '\357' in program` 一类非法字符错误；把输入法切到英文再敲代码。括号不匹配时，编辑器的括号高亮和自动缩进常能帮助定位。

```cpp
int a = 1；      // 错：全角分号
int b = (2 + 3;   // 错：缺少右括号
```

## 标识符与声明类错误

`'x' was not declared in this scope`（“x 在此作用域中未声明”，MSVC 为 C2065“未声明的标识符”）通常由拼写错误、变量定义在使用之后、缺少头文件或缺少 `std::` 引起。例如把 `std::cout` 写成 `cout`；把 `main` 拼成 `mian` 会得到链接错误而非此提示。同一作用域重复定义变量或函数报 `redefinition of ...`（“重复定义”，MSVC C2084“已有主体”）。函数只有声明没有实现时，编译能过但链接失败：GCC 报 `undefined reference to 'add(int, int)'`（“未定义引用”），MSVC 报 LNK2019。遇到“未声明”时按三步排查：拼写、定义或包含是否在使用之前、是否漏了命名空间或头文件。

```cpp
#include <iostream>
int main() {
    std::cout << count << '\n';   // 错：count 未声明
    return 0;
}
```

## 类型与函数匹配类错误

类型不匹配常见报错：`invalid conversion from 'const char*' to 'int'`（不能把字符串转成 int）；MSVC 对应 C2440“无法从……转换为……”。函数调用参数个数或类型不符时报 `no matching function for call to 'add(int)'`（“没有匹配的函数调用”），MSVC 报 C2660 或 C2664，先核对实参个数、类型、顺序及是否需要 `&`。仅返回类型不同的两个函数不能构成重载，会产生重复定义或歧义；默认参数也可能让重载调用产生歧义。类型不匹配时不要急着加强制转换，先想清楚数据原本应该是什么类型；字符串与整数、容器元素类型不要混用。

```cpp
#include <string>
int add(int a, int b) { return a + b; }
int main() {
    std::string s = "a";
    int n = add(1, s);   // 错：参数类型不匹配（no matching function）
    return 0;
}
```

## 诊断要点与修复流程

按“读第一条错误 → 定位行号及上一行 → 检查语法、声明、类型 → 最小改动 → 重新编译”循环。善用编译选项：g++ 加 `-Wall -Wextra`，MSVC 用 `/W4`，警告也可能反映真实缺陷。常见位置规律：漏分号、漏括号常报在下一行；未声明报在使用处；类型错误报在赋值或传参处；重复定义报在第二次定义处；链接错误表示某个声明没有对应定义。修完一处再编译，避免一次改太多而引入新问题。错误信息很长时，从最上面第一条 `error:` 看起；若报错指向系统头文件或模板深处，先找错误信息中第一个属于自己源文件的错误，必要时复制英文关键词检索。

```bash
# 典型修复循环：改一处，重新编译，看下一条
g++ -std=c++17 -Wall -Wextra main.cpp -o main
```
