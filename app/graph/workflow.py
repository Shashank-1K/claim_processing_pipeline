from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.graph.state import ClaimState


def build_claim_graph(service: object):
    graph = StateGraph(ClaimState)

    graph.add_node("segregator", service.segregator_node)
    graph.add_node("id_agent", service.id_agent_node)
    graph.add_node("discharge_summary_agent", service.discharge_summary_agent_node)
    graph.add_node("itemized_bill_agent", service.itemized_bill_agent_node)
    graph.add_node("aggregator", service.aggregator_node)

    graph.add_edge(START, "segregator")

    graph.add_edge("segregator", "id_agent")
    graph.add_edge("segregator", "discharge_summary_agent")
    graph.add_edge("segregator", "itemized_bill_agent")

    graph.add_edge("id_agent", "aggregator")
    graph.add_edge("discharge_summary_agent", "aggregator")
    graph.add_edge("itemized_bill_agent", "aggregator")

    graph.add_edge("aggregator", END)
    return graph.compile()
