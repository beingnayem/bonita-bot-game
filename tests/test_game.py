import os, tempfile
from ecosystem.agent import DQN
from ecosystem.game import World

def test_game_state_and_turn():
    with tempfile.TemporaryDirectory() as d:
        agent=DQN(24,5,os.path.join(d,"brain.npz"))
        world=World(agent)
        assert len(world.state()) == 24
        world.step(4)
        assert world.turn == 1
        assert len(agent.memory) == 1
