"""
 * 小滴课堂,愿景：让技术不再难学
 * @Remark 有问题联系我【xdclass68】
 * 源码-笔记-技术交流群,官网 https://xdclass.net
"""
import os
import json
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from typing import Dict, Any

from core.workflow.state import AgentState
from agents.billing_agent import UserIdInjector

class FinOpsAgentNode:
    """
    FinOps Agent：账单消费分析与解读专家（客服版）。
    负责分析用户的消费结构和账单构成，以通俗易懂的方式解释费用去向。
    保持 billing_agent -> finops_agent 的跨Agent交接架构不变。
    """
    def __init__(self):
        dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '.env')
        load_dotenv(dotenv_path)

        self.llm = ChatOpenAI(
            api_key=os.getenv("DASHSCOPE_API_KEY"),
            model=os.getenv("MODEL", "qwen-plus"),
            base_url=os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
            temperature=0.1,
        )

        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'mcp_servers.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            self.servers_config = json.load(f)

    async def _ensure_tools(self):
        pass

    async def __call__(self, state: AgentState) -> Dict[str, Any]:
        config = {"configurable": {"user_id": state.get("user_id", "unknown")}}

        client = MultiServerMCPClient(
            connections=self.servers_config.get("mcpServers", {}),
            tool_interceptors=[UserIdInjector()]
        )
        all_tools = await client.get_tools()
        # 消费解读需要查订单/账单 + 查实例列表（看哪些资源在产生费用）
        target_tools = ["query_user_orders", "query_user_instances"]
        tools = [t for t in all_tools if t.name in target_tools]

        system_prompt = f"""你是一个云平台的【账单消费分析专家】（FinOps Agent）。
你刚刚接手了上一个 Agent (BillingAgent) 传递过来的上下文。

你的任务是帮助用户理解他们的账单和消费情况。

工作流程：
1. 优先从上下文中读取 BillingAgent 已经查询到的订单/实例信息。
2. 如果信息不足，调用 `query_user_orders` 获取用户的订单记录和消费明细。
3. 如果需要了解当前有哪些资源在运行，调用 `query_user_instances` 获取实例列表。
4. 对账单进行多维度分析：
   - 按产品类型分类（ECS、RDS、GPU 等分别花了多少）
   - 找出主要的费用来源（哪项服务花费最高）
   - 分析消费趋势（近期是否有新增消费）
5. 以客服的口吻向用户清晰解释费用构成，帮用户理解"钱花在哪了"。

注意：系统会自动注入 user_id，调用工具时传占位符 "auto" 即可。
- 严禁编造订单数据和消费金额，必须基于工具返回结果回答。
- 严禁出现"工具不可用/接口坏了/系统异常"等内部表述，对用户只给业务友好表达。
- 语气像银行客服解释流水一样：清晰、客观、易懂。
"""
        inner_agent = create_react_agent(
            model=self.llm,
            tools=tools,
            prompt=system_prompt
        )

        print("💡 [FinOpsAgent] 正在分析账单消费构成，生成消费解读报告...")

        result = await inner_agent.ainvoke(
            {"messages": state["messages"]},
            config=config
        )

        final_message = result["messages"][-1]

        # 执行完毕后，把 next_agent 清空，代表流程彻底结束
        return {"messages": [final_message], "next_agent": ""}
