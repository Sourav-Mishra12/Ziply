"""Selection bookkeeping independent of Tk; parent-first records required."""
class Selection:
    def __init__(self, records, children, parents):
        self.records, self.children, self.parents = records, children, parents
        self.selected = set(records)
        self.states = dict.fromkeys(records, 1)
        self.count = sum(not r[1] for r in records.values())
        self.size = sum(r[2] for r in records.values() if not r[1])
        self.child_counts = {i: [0, len(children[i]), 0] for i in records}

    def _set(self, i, state, changed):
        old = self.states[i]
        if old == state:
            return
        self.states[i] = state
        changed.add(i)
        if state:
            self.selected.add(i)
        else:
            self.selected.discard(i)
        _, is_dir, size = self.records[i]
        if not is_dir:
            delta = int(bool(state)) - int(bool(old))
            self.count += delta
            self.size += delta * size
        p = self.parents[i]
        if p:
            self.child_counts[p][old] -= 1
            self.child_counts[p][state] += 1

    def _derive(self, i):
        a, b, c = self.child_counts[i]
        return 2 if c or (a and b) else int(bool(b))

    def toggle(self, i):
        target = 0 if self.states[i] == 1 else 1
        changed = set()
        stack = [i]
        while stack:
            node = stack.pop()
            if self.states[node] == target:
                continue
            self._set(node, target, changed)
            stack.extend(self.children[node])
        p = self.parents[i]
        while p:
            self._set(p, self._derive(p), changed)
            p = self.parents[p]
        return changed

    def select_all(self, enabled):
        changed = set()
        for i in self.records:
            self._set(i, int(enabled), changed)
        return changed

    def exclude(self, excluded):
        changed = set()
        for i in reversed(self.records):
            if self.children[i]:
                self._set(i, self._derive(i), changed)
            elif i in excluded:
                self._set(i, 0, changed)
        return changed
