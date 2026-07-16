"""
langchain 1.x 兼容层：将 langchain.chains.* → langchain_classic.chains.*

在 main.py 最顶部 import 此模块即可。
"""
import sys
import importlib

def _patch_langchain_chains():
    """将 langchain.chains 命名空间映射到 langchain_classic.chains"""

    # 避免重复修补
    if "langchain.chains" in sys.modules and not sys.modules["langchain.chains"].__name__.startswith("langchain_classic"):
        return

    # 确保 langchain_classic 已导入
    import langchain_classic.chains

    # 预加载所有已知的 chains 子模块
    _known_chains_modules = [
        "langchain_classic.chains",
        "langchain_classic.chains.base",
        "langchain_classic.chains.llm",
        "langchain_classic.chains.graph_qa",
        "langchain_classic.chains.graph_qa.cypher",
    ]

    for mod_name in _known_chains_modules:
        if mod_name not in sys.modules:
            try:
                importlib.import_module(mod_name)
            except ImportError:
                pass

    # 将所有 langchain_classic.chains.* 映射为 langchain.chains.*
    for mod_name in list(sys.modules.keys()):
        if mod_name.startswith("langchain_classic.chains"):
            alias = "langchain" + mod_name[len("langchain_classic"):]
            if alias not in sys.modules:
                sys.modules[alias] = sys.modules[mod_name]

_patch_langchain_chains()
