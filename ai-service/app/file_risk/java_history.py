"""First-parent Java maintenance activity and conditional change recommendations."""

from collections import Counter, defaultdict
from pathlib import PurePosixPath


class ChangeIndex:
    def __init__(self):
        self.frequency = Counter()
        self.last = {}
        self.links = defaultdict(Counter)
        self.joint_last = defaultdict(dict)
        self.step = 0

    def observe(self, touched, removed=()):
        self.step += 1
        for path in removed:
            self.frequency.pop(path, None)
            self.last.pop(path, None)
            for peer in self.links.pop(path, {}):
                self.links[peer].pop(path, None)
                self.joint_last[peer].pop(path, None)
            self.joint_last.pop(path, None)
        current = set(touched) - set(removed)
        self.frequency.update(current)
        for path in current:
            self.last[path] = self.step
            if len(current) <= 20:
                for peer in current - {path}:
                    self.links[path][peer] += 1
                    self.joint_last[path][peer] = self.step

    def rank(self, files, arm, seed=None):
        if arm not in {"frequency", "recent", "directory", "joint", "joint_recent", "joint_directory"}:
            raise ValueError(arm)
        if arm in {"directory", "joint", "joint_recent", "joint_directory"} and seed is None:
            raise ValueError("Conditional ranking needs a changed Java path")
        folder = PurePosixPath(seed).parent if seed else None

        def key(path):
            frequency = self.frequency[path]
            last = self.last.get(path, 0)
            if arm == "frequency":
                return -frequency, path
            if arm == "directory":
                return PurePosixPath(path).parent != folder, -last, path
            if arm == "joint_directory":
                return -self.links[seed][path], PurePosixPath(path).parent != folder, -last, path
            if arm == "joint":
                return -self.links[seed][path], -last, path
            if arm == "joint_recent":
                return -self.joint_last[seed].get(path, 0), -last, path
            return -last, path

        return sorted((path for path in files if path != seed), key=key)
