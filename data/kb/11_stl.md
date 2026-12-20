# 11 STL 容器与算法

> 来源：通用 C++17 标准库知识与课程综合拓展
> 标签：vector, string, map, sort, 迭代器, at, out_of_range, 算法, 容器边界

## vector 基础

`std::vector<T>` 是可变长数组，需包含 `<vector>`。`push_back(x)` 在末尾追加，`size()` 返回元素个数；`v[i]` 按下标访问，`v.at(i)` 带边界检查。可用初始化列表创建，也可用 `vector<int> v(n);` 创建 n 个默认值元素；二维数组写成嵌套的 vector。元素类型写在尖括号中，可以是整数、字符串或自定义结构体；容器长度会随插入自动增长，但不会替你检查越界。范围 `for (int x : v)` 遍历元素，修改时写 `for (int& x : v)`，它不依赖下标，适合整体遍历。`v[i]` 越界属于未定义行为，`v.at(i)` 越界则抛出 `std::out_of_range`。使用下标前先确认 `v` 非空且下标小于 `v.size()`，循环边界不要多走一位。

```cpp
std::vector<int> v = {1, 2, 3};
for (int x : v) std::cout << x << ' ';  // 1 2 3
```

## string 与 map

`std::map<K, V>` 是有序键值容器，需包含 `<map>`。`m[key] = value` 插入或修改，`m.count(key)` 判断键是否存在，`m.find(key)` 返回迭代器，找不到时等于 `m.end()`。注意 `m[key]` 在键不存在时会插入一个默认值，只查询不插入时应使用 `find` 或 `count`。`map` 按键升序排列，查找为对数复杂度；需要无序但更快的查找时可了解 `unordered_map`。遍历时可用 `for (const auto& [key, value] : m)`（C++17 结构化绑定），只读访问不会改容器。使用前先想清楚键与值分别表示什么，避免把计数和索引混在一起；`std::string` 的 `find`、`substr` 等用法与容器类似，遍历顺序由键决定。

```cpp
std::map<std::string, int> age;
age["Tom"] = 18;
auto it = age.find("Jerry");  // 找不到时为 age.end()
```

## 迭代器与算法

容器用 `begin()`/`end()` 提供迭代器，`end()` 指向最后一个元素之后，不能解引用；算法通常接收 `[begin, end)` 半开区间。`<algorithm>` 的 `std::sort` 默认升序，降序可传 `std::greater<int>()` 或自定义比较器；`std::find` 返回迭代器，与 `end()` 比较判断是否找到，`reverse`、`count`、`min_element` 也很常用。容器插入、删除或 vector 扩容后迭代器可能失效，循环中不要保存旧迭代器继续使用。排序前确认元素类型支持 `<`，自定义结构体要提供比较函数；比较器在相等时应返回 false，否则排序结果不可靠。使用前先确认区间与比较规则。

```cpp
std::sort(v.begin(), v.end());                       // 升序
std::sort(v.begin(), v.end(), std::greater<int>());  // 降序
```

## 常见错误与诊断

`v.at(i)` 越界会抛出 `std::out_of_range`；未捕获时 libstdc++ 常输出 `terminate called after throwing an instance of 'std::out_of_range'`（“抛出 std::out_of_range 后终止”）。`v[i]` 越界不抛异常，可能崩溃或静默改坏内存。常见原因是循环写成 `i <= v.size()`。`v[i]` 与 `v.at(i)` 的区别在于是否检查边界：调试时用 `at` 更容易暴露问题，确认无误后再换回 `[]`。下标从 0 开始，长度为 n 时合法下标是 0 到 n-1；越界多来自循环条件或下标计算错误，修好根因比捕获异常更重要，不要只改抛出异常的那一行。容器越界往往源于循环差一，先检查边界值。

```cpp
std::vector<int> v = {10, 20, 30};
for (int i = 0; i <= v.size(); ++i)
    std::cout << v.at(i) << '\n';  // i=3 时越界
```

## 修复建议与自测

先明确合法下标范围是 `0` 到 `size()-1`，循环条件改为 `i < v.size()`；若程序需要容错，可在 `at` 前检查或用 `try/catch (const std::out_of_range& e)` 捕获并提示，但不要用捕获掩盖越界缺陷。调试越界时可临时用 `at` 替代 `[]`，确认无误后再换回。查询 `map` 用 `find` 或 `count`，避免无意插入。自测覆盖空容器、单元素、末元素、越界查询；排序题检查比较器在相等时是否返回 `false`。若题目涉及去重、计数或排序，优先选用 `sort`、`unique`、`map` 等标准工具，减少手写循环的边界错误；libstdc++ 可用 `-D_GLIBCXX_DEBUG` 帮助发现下标越界。

```cpp
for (int i = 0; i < static_cast<int>(v.size()); ++i)
    std::cout << v.at(i) << '\n';
if (m.count(key)) std::cout << "found\n";
```
