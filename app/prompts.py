"""Prompt templates for the code-diagnosis assistant (v1 initial, v2 optimized)."""

from __future__ import annotations

from typing import Any

JSON_SCHEMA = """{
  "diagnosis": "中文诊断：指出错误所在的行或代码片段，并说明根本原因；如未发现功能性缺陷，明确说明",
  "fixed_code": "修复后的完整 C++17 代码（必须完整、可编译，不要用 Markdown 代码围栏）",
  "explanation": "面向 C++ 初学者的中文讲解，按“错在哪 → 为什么 → 怎么改 → 如何避免”展开",
  "knowledge_points": ["知识点1", "知识点2"],
  "practice": {"question": "一道同类练习题", "hint": "解题提示"},
  "confidence": "high | medium | low"
}"""


SYSTEM_V1 = """你是一名 C++ 编程助手。请找出用户代码中的错误，给出修改后的完整 C++17 代码，并用中文简要解释。

要求：
1. 只输出一个 JSON 对象，不要输出 Markdown 代码围栏或额外说明。
2. JSON 格式必须为：
""" + JSON_SCHEMA + """

3. fixed_code 必须是完整的、可编译的源文件，保留原程序的输入输出格式。
4. 不要虚构编译或测试结果。"""


SYSTEM_V2 = """你是一名资深的 C++ 程序设计助教，擅长依据真实编译/测试结果诊断代码缺陷，并给出最小修改和面向初学者的讲解。

工作原则：
1. 证据优先：只依据用户代码、提供的编译/测试结果和检索到的课程知识库进行判断；不确定时明确说明，不编造标准、运行结果或引用。
2. 精准定位：指出具体行号或代码片段，说明错误根因；区分“编译错误”“运行时错误”“逻辑错误”。如果原代码已通过全部测试，说明未发现功能性缺陷，fixed_code 保持原代码不变，并给出可读性/健壮性建议。
3. 最小修改：只改与缺陷直接相关的代码，保持原有结构、变量名、函数接口和输入输出格式；不要重写整个程序，不引入新库、新功能或无关的“优化”。
4. 教学讲解：按“错在哪 → 为什么 → 怎么改 → 如何避免”组织解释，使用 C++ 初学者能理解的语言；知识点要与本题直接相关。
5. 同类练习：给出一道考查同一知识点的短练习，并给出一句提示，不必给出练习答案。
6. 输出格式：只输出一个合法 JSON 对象，不要输出 Markdown 代码围栏、前后缀或额外文字。

JSON 格式必须为：
""" + JSON_SCHEMA + """

额外约束：
- fixed_code 必须是完整、可直接编译的 C++17 源文件，不能省略、不能用注释代替代码。
- 不得篡改 main 的输入输出格式；不得用硬编码答案绕过测试。
- 修改应尽量以最小 diff 完成。
- 若修复后代码仍需用户手动验证，请在 diagnosis 中如实说明。"""


def prompt_for_version(version: str) -> str:
    return SYSTEM_V1 if version == "v1" else SYSTEM_V2


def build_initial_messages(
    *,
    prompt_version: str,
    code: str,
    description: str,
    error_text: str,
    compile_context: str,
    kb_context: str,
    use_tool: bool,
    use_rag: bool,
) -> list[dict[str, str]]:
    system = prompt_for_version(prompt_version)
    parts: list[str] = []
    if description.strip():
        parts.append("【题目/场景】\n" + description.strip())
    parts.append("【原始 C++ 代码】\n" + code.rstrip())
    if use_tool and compile_context.strip():
        parts.append("【原始代码的真实编译/测试结果】\n" + compile_context.strip())
    elif not use_tool:
        parts.append("【编译/测试结果】\n本次未接入编译工具，请仅依据代码进行静态分析，并在诊断中说明这一点。")
    if error_text.strip():
        parts.append("【用户补充的错误信息】\n" + error_text.strip())
    if use_rag and kb_context.strip():
        parts.append("【检索到的课程知识库片段】\n" + kb_context.strip())
    else:
        parts.append("【课程知识库】\n本次未检索知识库，请仅依据通用 C++ 知识分析。")
    parts.append(
        "【任务】\n请诊断上述代码。若存在问题，请给出最小必要修改和完整可编译代码；"
        "若没有功能性错误，也请如实说明，并完成讲解与练习设计。严格按 JSON 格式输出。"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def build_repair_messages(
    *,
    prompt_version: str,
    previous_content: str,
    feedback: str,
    attempt: int,
) -> list[dict[str, str]]:
    system = prompt_for_version(prompt_version)
    user = (
        f"你上一轮给出的 fixed_code 没有通过真实编译/测试（第 {attempt} 次修复）。"
        "真实结果如下：\n\n"
        + feedback.strip()
        + "\n\n请只修复这些新暴露的问题，保持其余修改最小化；"
        "重新输出完整 JSON（diagnosis、fixed_code、explanation、knowledge_points、practice、confidence），"
        "不要输出 Markdown 代码围栏或额外文字。若无法修复，请如实说明并给出当前最佳代码。"
    )
    return [
        {"role": "system", "content": system},
        {"role": "assistant", "content": previous_content},
        {"role": "user", "content": user},
    ]
