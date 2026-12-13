"""A compact NumPy Deep Q-Network with replay memory and persistent weights."""
from __future__ import annotations
import os
import random
from collections import deque
import numpy as np

class DQN:
    def __init__(self, state_size: int, action_size: int, model_path: str):
        self.state_size = state_size
        self.action_size = action_size
        self.model_path = model_path
        self.hidden = 96
        self.gamma = 0.94
        self.lr = 0.0007
        self.epsilon = 0.30
        self.epsilon_min = 0.035
        self.epsilon_decay = 0.997
        self.batch_size = 48
        self.memory = deque(maxlen=12000)
        self.steps = 0
        self.last_action_exploratory = False
        self.last_q_values = None
        self.w1 = np.random.randn(state_size, self.hidden).astype(np.float32) * np.sqrt(2/state_size)
        self.b1 = np.zeros(self.hidden, np.float32)
        self.w2 = np.random.randn(self.hidden, self.hidden).astype(np.float32) * np.sqrt(2/self.hidden)
        self.b2 = np.zeros(self.hidden, np.float32)
        self.w3 = np.random.randn(self.hidden, action_size).astype(np.float32) * 0.025
        self.b3 = np.zeros(action_size, np.float32)
        self.target = self._copy_weights()
        self.m = [np.zeros_like(x) for x in self._params()]
        self.v = [np.zeros_like(x) for x in self._params()]
        self.load()

    def _params(self):
        return [self.w1, self.b1, self.w2, self.b2, self.w3, self.b3]

    def _copy_weights(self):
        return [x.copy() for x in self._params()]

    def _forward(self, x, weights=None, cache=False):
        w1,b1,w2,b2,w3,b3 = weights if weights is not None else self._params()
        z1 = x @ w1 + b1
        h1 = np.maximum(z1, 0)
        z2 = h1 @ w2 + b2
        h2 = np.maximum(z2, 0)
        q = h2 @ w3 + b3
        return (q, (x,z1,h1,z2,h2)) if cache else q

    def act(self, state, training=True):
        if training and random.random() < self.epsilon:
            self.last_action_exploratory = True
            self.last_q_values = None
            return random.randrange(self.action_size)
        q_values = self._forward(np.asarray(state, np.float32)[None, :])[0]
        self.last_action_exploratory = False
        self.last_q_values = q_values.copy()
        return int(np.argmax(q_values))

    def remember(self, state, action, reward, next_state, done):
        self.memory.append((np.asarray(state, np.float32), int(action), float(reward),
                            np.asarray(next_state, np.float32), bool(done)))

    def train_step(self):
        if len(self.memory) < self.batch_size:
            return None
        batch = random.sample(self.memory, self.batch_size)
        states = np.stack([b[0] for b in batch])
        actions = np.array([b[1] for b in batch], dtype=np.int64)
        rewards = np.array([b[2] for b in batch], dtype=np.float32)
        next_states = np.stack([b[3] for b in batch])
        dones = np.array([b[4] for b in batch], dtype=np.float32)

        q, cache = self._forward(states, cache=True)
        next_q = self._forward(next_states, self.target)
        targets = q.copy()
        targets[np.arange(self.batch_size), actions] = rewards + (1-dones)*self.gamma*np.max(next_q, axis=1)
        diff = q - targets
        loss = float(np.mean(diff**2))
        dq = (2.0 / self.batch_size) * diff
        x,z1,h1,z2,h2 = cache
        gw3 = h2.T @ dq
        gb3 = dq.sum(axis=0)
        dh2 = dq @ self.w3.T
        dz2 = dh2 * (z2 > 0)
        gw2 = h1.T @ dz2
        gb2 = dz2.sum(axis=0)
        dh1 = dz2 @ self.w2.T
        dz1 = dh1 * (z1 > 0)
        gw1 = x.T @ dz1
        gb1 = dz1.sum(axis=0)
        grads = [gw1,gb1,gw2,gb2,gw3,gb3]
        self.steps += 1
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        for i, (p,g) in enumerate(zip(self._params(), grads)):
            self.m[i] = beta1*self.m[i] + (1-beta1)*g
            self.v[i] = beta2*self.v[i] + (1-beta2)*(g*g)
            mh = self.m[i] / (1-beta1**self.steps)
            vh = self.v[i] / (1-beta2**self.steps)
            p -= self.lr * mh / (np.sqrt(vh)+eps)
        if self.steps % 35 == 0:
            self.target = self._copy_weights()
        self.epsilon = max(self.epsilon_min, self.epsilon*self.epsilon_decay)
        return loss

    def save(self):
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        np.savez_compressed(self.model_path, *self._params(),
                            epsilon=np.array([self.epsilon], np.float32),
                            steps=np.array([self.steps], np.int64))

    def load(self):
        if not os.path.exists(self.model_path):
            return
        try:
            data = np.load(self.model_path)
            for i, p in enumerate(self._params()):
                key = f"arr_{i}"
                if data[key].shape == p.shape:
                    p[:] = data[key]
            self.target = self._copy_weights()
            self.epsilon = float(data["epsilon"][0])
            self.steps = int(data["steps"][0])
        except Exception:
            # A damaged or incompatible checkpoint should never prevent the game launching.
            pass
