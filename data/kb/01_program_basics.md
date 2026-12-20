# 01 程序结构与编译过程

> 来源：课程课件《第1章 绪论》与通用 C++17 知识整理
> 标签：程序结构, 编译过程, 预处理, 链接, main函数, 头文件, 命名空间, 编译错误

## 从源文件到可执行程序

C++ 程序从源文件到可执行文件通常经过预处理、编译（含汇编）和链接三个阶段：预处理展开 `#include` 与宏，编译检查语法并生成目标文件，链接把目标文件与库合并成可执行程序。g++ 常用命令是 `g++ -std=c++17 -Wall -Wextra main.cpp -o main`，MSVC 开发者命令行用 `cl /nologo /EHsc /std:c++17 main.cpp`。语法错误在编译阶段报告，只有声明没有定义通常在链接阶段才报错，据此可判断问题出在哪一步。初学时不必背命令，但要记住：改完源码必须重新编译，运行的是新生成的可执行文件，而不是旧程序。

```cpp
// 编译并运行（g++）
// g++ -std=c++17 -Wall -Wextra main.cpp -o main
// ./main
```

## 程序骨架与 main 函数

一个可运行程序必须有且只有一个 `main` 函数，程序从它开始执行。`#include <iostream>` 引入输入输出设施，`std::cout`、`std::endl` 都位于命名空间 `std` 中；`using namespace std;` 可以省去 `std::`，但更推荐显式写出。`main` 应返回 `int`，正常结束返回 0；C++ 规定执行到 `main` 末尾等价于 `return 0;`，初学阶段仍建议显式写出。程序入口的名字必须准确写成 `main`，大小写敏感，写成 `Main` 或 `mian` 都无法通过链接。每条语句以分号结束，函数体用花括号包围，缩进不影响语义但能帮助发现括号配对。下面的骨架可直接编译运行：

```cpp
#include <iostream>
int main() {
    std::cout << "Hello, C++!" << std::endl;
    return 0;
}
```

## 常见错误：未声明标识符与链接失败

常见问题是漏写 `std::` 或头文件。写 `cout` 会报 `'cout' was not declared in this scope`（“cout 在此作用域中未声明”）；漏写 `#include <iostream>` 则报 `'cout' is not a member of 'std'`（“cout 不是 std 的成员”）。改法是补头文件并写 `std::cout`，或加 `using namespace std;`；后者在头文件中容易引起名字冲突，推荐写 `std::`。编译能过但链接失败时，多为函数只声明未定义，报 `undefined reference to 'add(int, int)'`（“未定义引用”）；函数体写两遍报 `multiple definition of ...`（“重复定义”）。遇到这类报错，按“头文件是否包含、命名空间是否写全、函数是否有定义”的顺序排查，定位后只改对应位置再编译。

```cpp
#include <iostream>
int main() {
    cout << "Hi";   // 错：未写命名空间
}
```

## 诊断要点

先读**第一条** `error`，后面的报错常是连锁反应，修好第一条后可能自动消失。报错格式一般是“文件:行:列: error: 信息”，把行号定位到出错行及其上一行——漏分号常报到下一行。区分阶段：指向源码的 `error:` 多为编译错误；`undefined reference`、`unresolved external symbol`（MSVC LNK2019）出现在链接阶段。打开警告选项 `-Wall -Wextra`（MSVC 用 `/W4`），未初始化、变量未使用等隐患会提前暴露。看到 `std::` 相关报错，先检查 `#include` 与命名空间。若同一文件里既有 error 又有警告，先处理 error，再看 warning。错误和警告不要混在一起看，先让程序无错编译。

```cpp
int add(int a, int b);            // 只有声明
int main() { return add(1, 2); }  // 可编译，但链接失败
```

## 修复建议与自测

修复时只改必要位置并立即重新编译，再运行核对输出。把上例改为 `std::cout << "Hi" << std::endl;` 后，预期输出 `Hi` 并换行。自测确认三点：能无错误编译；输出与样例一致；没有新增警告。若报链接错误，先确认函数是否只有声明、是否把定义写了两次，可临时补一个空函数体验证链接是否通过。养成“保存后马上编译”的习惯，不要等全部写完再统一编译。不要为了让程序“先跑起来”而注释掉报错行，那通常会把编译错误变成更难的运行错误。

```cpp
#include <iostream>
int main() {
    std::cout << "Hi" << std::endl;
    return 0;
}
```
