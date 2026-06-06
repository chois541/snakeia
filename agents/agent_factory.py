from agents.bfs_agent import BFSAgent
from agents.human_agent import HumanAgent
from agents.simple_agent import SimpleAgent
from agents.rl_agent import RLAgent


def create_agent(
    agent_name
):

    agents = {

        "human": HumanAgent(),

        "simple": SimpleAgent(),

        "bfs": BFSAgent()

        ,

        "rl": RLAgent()

    }


    return agents[
        agent_name
    ]