"""Game rules and state representation for Ecosystem: The Survival Experiment."""
from __future__ import annotations
import random
import math
from collections import deque

W, H = 20, 14
ACTIONS = [(0,-1),(1,0),(0,1),(-1,0),(0,0)]
ACTION_NAMES = ["NORTH","EAST","SOUTH","WEST","WAIT"]
MAX_TURNS = 90
GOAL_FRUIT = 8

class World:
    def __init__(self, agent):
        self.agent = agent
        self.map_version = 0
        self.reset()

    def reset(self):
        self.turn = 0
        self.score = 0
        self.player = (2, H//2)
        self.predator = (W-3, H//2)
        self.rocks = set()
        self.bushes = set()
        self.fruits = set()
        self._generate_map()
        self.map_version += 1
        self.done = False
        self.result = None
        self.last_loss = None
        self.last_ai_action = 4
        self.last_reward = 0.0
        self.losses = []
        self._spawn_fruit(7)
        self._last_distance = self.distance()
        self._prev_state = self.state()
        self.agent_episode_steps = 0
        self.last_step_info = None

    def _generate_map(self):
        protected = {self.player, self.predator}
        for _ in range(48):
            p = (random.randrange(1,W-1), random.randrange(1,H-1))
            if p not in protected and abs(p[0]-self.player[0])+abs(p[1]-self.player[1]) > 3 and abs(p[0]-self.predator[0])+abs(p[1]-self.predator[1]) > 3:
                self.rocks.add(p)
        for _ in range(24):
            p = (random.randrange(1,W-1), random.randrange(1,H-1))
            if p not in protected and p not in self.rocks:
                self.bushes.add(p)

    def _spawn_fruit(self, count=1):
        for _ in range(count):
            candidates = [(x,y) for x in range(1,W-1) for y in range(1,H-1)
                          if (x,y) not in self.rocks and (x,y) not in self.bushes
                          and (x,y) not in self.fruits and (x,y) not in (self.player,self.predator)]
            if candidates:
                self.fruits.add(random.choice(candidates))

    def distance(self):
        return abs(self.player[0]-self.predator[0]) + abs(self.player[1]-self.predator[1])

    def _valid(self, p):
        return 0 <= p[0] < W and 0 <= p[1] < H and p not in self.rocks

    def _nearest(self, origin, points):
        if not points:
            return (0,0,1.0)
        p = min(points, key=lambda q: abs(q[0]-origin[0])+abs(q[1]-origin[1]))
        return ((p[0]-origin[0])/W, (p[1]-origin[1])/H,
                min(1.0,(abs(p[0]-origin[0])+abs(p[1]-origin[1]))/(W+H)))

    def state(self):
        px,py = self.player
        ax,ay = self.predator
        fx,fy,fd = self._nearest(self.predator, self.fruits)
        bx,by,bd = self._nearest(self.predator, self.bushes)
        local = []
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                p=(ax+dx,ay+dy)
                local.append(1.0 if not self._valid(p) else 0.0)
        return [
            px/W, py/H, ax/W, ay/H,
            (px-ax)/W, (py-ay)/H, self.distance()/(W+H),
            fx,fy,fd,bx,by,bd,
            self.turn/MAX_TURNS, self.score/GOAL_FRUIT,
            *local
        ]

    def _line_of_sight(self):
        # Simple row/column sight signal; bushes obscure direct observation.
        px,py=self.player; ax,ay=self.predator
        if px==ax or py==ay:
            steps=max(abs(px-ax),abs(py-ay))
            for i in range(1,steps):
                x=ax+(px-ax)*i//steps; y=ay+(py-ay)*i//steps
                if (x,y) in self.bushes or (x,y) in self.rocks:
                    return False
            return True
        return False

    def step(self, player_action):
        if self.done:
            return
        player_prev = self.player
        predator_prev = self.predator
        dist_start = self.distance()
        dx,dy=ACTIONS[player_action]
        candidate=(self.player[0]+dx,self.player[1]+dy)
        player_blocked = (player_action != 4) and (not self._valid(candidate))
        if self._valid(candidate):
            self.player=candidate
        self.turn += 1
        collected_fruit = False
        collected_pos = None
        if self.player in self.fruits:
            collected_fruit = True
            collected_pos = self.player
            self.fruits.remove(self.player)
            self.score += 1
            self._spawn_fruit(1)
        near_obstacle = any(
            not self._valid((self.player[0] + ox, self.player[1] + oy))
            for ox, oy in ((0, -1), (1, 0), (0, 1), (-1, 0))
        )
        in_bush = self.player in self.bushes
        if self.score >= GOAL_FRUIT:
            self.done=True; self.result="SURVIVED"; self._finish(18.0)
            self.last_step_info = {
                "turn": self.turn,
                "player_action": player_action,
                "player_prev": player_prev,
                "player_pos": self.player,
                "player_blocked": player_blocked,
                "in_bush": in_bush,
                "near_obstacle": near_obstacle,
                "collected_fruit": collected_fruit,
                "collected_pos": collected_pos,
                "predator_acted": False,
                "predator_action": self.last_ai_action,
                "predator_prev": predator_prev,
                "predator_pos": self.predator,
                "predator_exploratory": False,
                "line_of_sight": self._line_of_sight(),
                "dist_before_predator": dist_start,
                "dist_after_predator": self.distance(),
                "reward": -18.0,
                "loss": self.last_loss,
                "done": True,
                "result": self.result,
            }
            return
        if self.turn >= MAX_TURNS:
            self.done=True; self.result="SURVIVED"; self._finish(12.0)
            self.last_step_info = {
                "turn": self.turn,
                "player_action": player_action,
                "player_prev": player_prev,
                "player_pos": self.player,
                "player_blocked": player_blocked,
                "in_bush": in_bush,
                "near_obstacle": near_obstacle,
                "collected_fruit": collected_fruit,
                "collected_pos": collected_pos,
                "predator_acted": False,
                "predator_action": self.last_ai_action,
                "predator_prev": predator_prev,
                "predator_pos": self.predator,
                "predator_exploratory": False,
                "line_of_sight": self._line_of_sight(),
                "dist_before_predator": dist_start,
                "dist_after_predator": self.distance(),
                "reward": -12.0,
                "loss": self.last_loss,
                "done": True,
                "result": self.result,
            }
            return

        old_distance=self.distance()
        state=self.state()
        # If player is hidden in a bush, add uncertainty to the predator's observation.
        if self.player in self.bushes and not self._line_of_sight():
            state[4] *= 0.45; state[5] *= 0.45
        action=self.agent.act(state, training=True)
        exploratory = bool(getattr(self.agent, "last_action_exploratory", False))
        self.last_ai_action=action
        adx,ady=ACTIONS[action]
        next_pos=(self.predator[0]+adx,self.predator[1]+ady)
        if self._valid(next_pos):
            self.predator=next_pos
        new_distance=self.distance()
        caught = self.predator == self.player or new_distance <= 1
        has_los = self._line_of_sight()
        reward = (old_distance-new_distance)*0.24 - 0.035
        if has_los:
            reward += 0.025
        if caught:
            reward += 16.0
            self.done=True; self.result="CAUGHT"
        elif self.turn >= MAX_TURNS:
            reward -= 12.0
            self.done=True; self.result="SURVIVED"
        next_state=self.state()
        self.agent.remember(state, action, reward, next_state, self.done)
        loss=self.agent.train_step()
        self.last_loss=loss
        if loss is not None:
            self.losses.append(loss)
        self.last_reward=reward
        self.agent_episode_steps += 1
        self.last_step_info = {
            "turn": self.turn,
            "player_action": player_action,
            "player_prev": player_prev,
            "player_pos": self.player,
            "player_blocked": player_blocked,
            "in_bush": in_bush,
            "near_obstacle": near_obstacle,
            "collected_fruit": collected_fruit,
            "collected_pos": collected_pos,
            "predator_acted": True,
            "predator_action": action,
            "predator_prev": predator_prev,
            "predator_pos": self.predator,
            "predator_exploratory": exploratory,
            "line_of_sight": has_los,
            "dist_before_predator": old_distance,
            "dist_after_predator": new_distance,
            "reward": reward,
            "loss": loss,
            "done": self.done,
            "result": self.result,
        }
        if self.done:
            self.agent.save()
        else:
            self._prev_state=next_state

    def _finish(self, reward):
        # Survival is a negative terminal outcome for the predator.
        s=self.state()
        self.agent.remember(s, self.last_ai_action, -reward, s, True)
        loss=self.agent.train_step()
        self.last_loss=loss
        if loss is not None:
            self.losses.append(loss)
        self.last_reward=-reward
        self.agent.save()

    def restart(self):
        self.agent.save()
        self.reset()
