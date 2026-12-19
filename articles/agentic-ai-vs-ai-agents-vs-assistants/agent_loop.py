"""A minimal agentic loop: perceive -> plan -> act -> observe, until done or out of budget.

`llm(messages)` is any chat model that returns either {"tool": name, "args": {...}}
or {"final": text}. Plug in your provider's tool-calling API; see demo() for a fake one.
"""
import subprocess


def run_shell(cmd: str) -> str:                       # the only tool: a shell. Run the whole loop inside a container or VM
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
    return f"exit={p.returncode}\n{(p.stdout + p.stderr)[-4000:]}"


TOOLS = {"shell": run_shell}


def agent(goal: str, llm, max_steps: int = 20) -> str:
    messages = [{"role": "user", "content": goal}]    # perceive: the goal and the context
    for step in range(max_steps):                     # code caps the loop, not the model
        decision = llm(messages)                      # plan: the model picks the next action
        if "final" in decision:
            return decision["final"]                  # the model decides it is done
        tool = TOOLS.get(decision["tool"])
        if tool is None:                              # unknown tool: tell the model, keep going
            result = f"error: no tool {decision['tool']!r}"
        else:
            result = tool(**decision["args"])         # act: run the tool
        messages.append({"role": "assistant", "content": str(decision)})
        messages.append({"role": "tool", "content": result})   # observe: feed the result back
    return "stopped: step budget exhausted"           # escalate to a person here


def demo():
    """Runs offline with a scripted 'model' so you can see the loop turn."""
    script = iter([
        {"tool": "shell", "args": {"cmd": "printf 'def add(a, b):\\n    return a - b\\n' > calc.py"}},
        {"tool": "shell", "args": {"cmd": "python3 -B -c 'from calc import add; assert add(2, 2) == 4'"}},
        {"tool": "shell", "args": {"cmd": "sed -i 's/a - b/a + b/' calc.py"}},
        {"tool": "shell", "args": {"cmd": "python3 -B -c 'from calc import add; assert add(2, 2) == 4' && echo ok"}},
        {"final": "add() fixed; test passes"},
    ])

    def fake_llm(messages):
        if messages[-1]["role"] == "tool":
            print("  observe:", messages[-1]["content"].splitlines()[0])
        decision = next(script)
        print("plan/act:", decision)
        return decision

    print(agent("Make add(2, 2) return 4 in calc.py", fake_llm))


if __name__ == "__main__":
    demo()
