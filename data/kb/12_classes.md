# 12 类与对象基础

> 来源：通用 C++17 面向对象知识与课程综合拓展
> 标签：类, 对象, 构造函数, 析构函数, 封装, const成员函数, 拷贝构造, 深拷贝

## 类、对象与封装

`class` 把数据成员和成员函数封装在一起，默认访问权限是 `private`（`struct` 默认 `public`）；`public` 成员可被外部访问，`private` 成员只能由类内成员函数访问。对象是类的一个实例：`Student s;` 创建对象，通过 `s.name`、`s.setScore(90)` 访问 public 成员。成员函数可在类内定义，也可用 `Student::` 在类外定义。封装的意义是把数据与操作放在一起，并通过接口限制非法修改；常见做法是把数据设为 `private`，提供 `getX()`、`setX()` 接口。同类对象的成员函数可直接访问彼此的私有成员，外部代码只能走 public 接口。

```cpp
class Student {
    std::string name;
    int score = 0;
public:
    void setScore(int s) { if (s >= 0) score = s; }
    int getScore() const { return score; }
};
```

## 构造函数与析构函数

构造函数与类同名、无返回类型，创建对象时自动调用，用于初始化成员；可用初始化列表 `Student(std::string n, int s) : name(std::move(n)), score(s) {}`，比在函数体里赋值更直接。析构函数名为 `~类名()`，对象生命周期结束时自动调用，常用于释放动态内存。没有写任何构造函数时，编译器会生成默认构造函数；一旦写了带参构造，默认构造不再自动生成。定义对象时要传对参数，`Student s;` 需要可用的默认构造函数。初始化列表按成员声明顺序执行，与书写顺序无关，成员之间有依赖时要注意声明顺序。

```cpp
class Student {
    std::string name;
    int score;
public:
    Student(std::string n, int s) : name(n), score(s) {}
    ~Student() {}
};
Student a("Tom", 90);   // 调用带参构造
// Student b;           // 错：没有默认构造函数
```

## 拷贝、赋值与深拷贝

用已有对象初始化新对象会调用拷贝构造函数，`a = b` 调用拷贝赋值运算符；不写时编译器生成逐成员复制的版本。若类中有裸指针成员，默认浅拷贝会让两个对象指向同一块内存，析构时重复释放（double free）。此时需要自定义拷贝构造和拷贝赋值，为新对象重新分配并复制内容（深拷贝），同时处理自赋值；更简单的做法是改用 `std::string`、`std::vector` 这类会自动管理内存的成员。是否深拷贝取决于成员是否拥有资源：标准容器成员已经处理好复制，裸指针则需要自己实现。

```cpp
class Scores {
    std::vector<int> v;   // vector 成员会正确深拷贝
public:
    void add(int x) { v.push_back(x); }
};
```

## const 正确性

`const` 成员函数承诺不修改对象状态，写法是在参数列表后加 `const`：`int getScore() const;`。`const` 对象只能调用 `const` 成员函数；普通成员函数若没标 `const`，就无法在 `const` 对象或 `const` 引用上调用。只读操作（如 getter）常应标 `const`；只读函数不能改动成员，若成员函数不修改对象，就应加上 `const`。需要修改成员的函数不能标 `const`。`const` 引用参数能接收常量对象和临时对象，又能避免复制，是传参的常用形式。若需要只读和可写两个版本，可成对重载。

```cpp
class Counter {
    int value = 0;
public:
    int get() const { return value; }
    void inc() { ++value; }
};
const Counter c;
// c.inc();   // 错：const 对象不能调用非 const 成员函数
// c.get();   // 对
```

## 常见错误与诊断

构造参数不匹配时，GCC 报 `error: no matching function for call to 'Student::Student()'`（“没有匹配的构造函数调用”），常见原因是定义了带参构造却仍按无参方式创建对象；MSVC 报 C2512。访问私有成员会报错，提示 `'score' is a private member of 'Student'`（“score 是私有成员”）。对 `const` 对象调用非 `const` 成员函数会报 `discards qualifiers`（“丢弃 const 限定符”）。含裸指针成员却使用默认拷贝时，析构阶段可能崩溃或报 double free；两个对象共享同一块内存、改一处另一处也变，往往是浅拷贝的信号。构造函数的参数要由创建者按声明传入，对象创建方式决定了需要哪些构造函数。

```cpp
class A { int x; public: A(int v) : x(v) {} };
A a;   // 错：没有默认构造函数，报 no matching function for call
```

## 修复建议与自测

先设计接口再写实现：哪些数据需要保护、哪些成员函数只读（加 `const`）、构造时需要哪些参数。构造函数的参数默认值或重载要覆盖实际创建方式（`A a;` 需要默认构造）。含动态资源时优先改用 `std::string`、`std::vector` 成员；若必须用裸指针，同时实现析构、拷贝构造和拷贝赋值（Rule of Three）。自测分别创建普通对象、`const` 对象和拷贝对象，确认拷贝后修改互不影响、析构不崩溃；再检查 getter 是否都加上了 `const`。若类需要作为 `map` 的键或参与排序，还要提供比较方式，并确保比较覆盖所有关键成员。

```cpp
class Counter {
    int value = 0;
public:
    int get() const { return value; }
    void inc() { ++value; }
};
int main() {
    const Counter c;
    return c.get();   // 只调用 const 成员函数
}
```
