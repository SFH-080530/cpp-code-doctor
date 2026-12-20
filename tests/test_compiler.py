from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.compiler import compile_and_test, toolchain_info

GOOD = r"""
#include <iostream>
int main() {
    int a, b;
    std::cin >> a >> b;
    std::cout << a + b << "\n";
    return 0;
}
"""

BAD = r"""
#include <iostream>
int main() {
    int a, b;
    std::cin >> a >> b
    std::cout << a + b << "\n";
    return 0;
}
"""

TESTS = [
    {"name": "样例1", "stdin": "3 5\n", "expected_stdout": "8\n"},
    {"name": "样例2", "stdin": "-2 7\n", "expected_stdout": "5\n"},
]


def main() -> None:
    print("toolchain:", json.dumps(toolchain_info(), ensure_ascii=False))
    good = compile_and_test(GOOD, TESTS)
    print("good:", json.dumps(good, ensure_ascii=False, indent=2))
    assert good["compiled"], good
    assert good["tests_passed"] == 2, good
    bad = compile_and_test(BAD, TESTS)
    print("bad compiled:", bad["compiled"], "output:", bad["compile_output"][:160])
    assert not bad["compiled"]
    blocked = compile_and_test('#include <cstdlib>\nint main(){ system("echo hi"); }', [])
    assert blocked["blocked"], blocked
    print("blocked:", blocked["blocked"])
    timeout_case = compile_and_test(
        r"""
#include <iostream>
int main(){ while(true){} }
""",
        [{"name": "超时", "stdin": "", "expected_stdout": ""}],
        run_timeout=1,
    )
    print("timeout:", timeout_case["tests"][0]["timed_out"])
    assert timeout_case["tests"][0]["timed_out"]
    print("ALL COMPILER TESTS PASSED")


if __name__ == "__main__":
    main()
