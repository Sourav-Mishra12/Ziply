from pathlib import Path
from selection import Selection

def make():
    records = {'d': (Path('d'), True, 0), 'a': (Path('d/a'), False, 10), 'b': (Path('d/b'), False, 20), 'e': (Path('empty'), True, 0)}
    return Selection(records, {'d':['a','b'], 'a':[], 'b':[], 'e':[]}, {'d':'','a':'d','b':'d','e':''})

def test_toggle_partial():
    m = make()
    assert m.toggle('a') == {'a','d'}
    assert m.states['d'] == 2 and m.count == 1 and m.size == 20
    assert m.toggle('d') == {'a','d'}
    assert m.count == 2 and m.size == 30
    assert m.toggle('d') == {'a','b','d'}
    assert m.selected == {'e'} and m.count == 0

def test_all_exclude():
    m = make()
    m.select_all(False)
    assert not m.selected and m.size == 0
    m.select_all(True)
    m.exclude({'d','a','b'})
    assert m.selected == {'e'}
    m.toggle('e')
    assert not m.selected

def test_large_single_toggle():
    n = 10000
    ids = [str(i) for i in range(n)]
    records = {'d': (Path('d'), True, 0), **{i:(Path('d')/i,False,1) for i in ids}}
    m = Selection(records, {'d':ids, **{i:[] for i in ids}}, {'d':'', **{i:'d' for i in ids}})
    assert m.toggle('0') == {'d','0'}
    assert m.count == n-1 and m.size == n-1

def test_nested_random_operations():
    import random
    rng = random.Random(42)
    records = {'r':(Path('r'),True,0), 'd':(Path('r/d'),True,0), 'a':(Path('r/d/a'),False,4), 'b':(Path('r/d/b'),False,7), 'c':(Path('r/c'),False,9)}
    children = {'r':['d','c'],'d':['a','b'],'a':[],'b':[],'c':[]}
    parents = {'r':'','d':'r','a':'d','b':'d','c':'r'}
    m = Selection(records, children, parents)
    for _ in range(300):
        m.toggle(rng.choice(list(records)))
        for i in reversed(records):
            if children[i]:
                vals = [m.states[k] for k in children[i]]
                assert m.states[i] == (1 if all(v == 1 for v in vals) else 0 if all(v == 0 for v in vals) else 2)
        assert m.count == sum(not records[i][1] for i in m.selected)
        assert m.size == sum(records[i][2] for i in m.selected if not records[i][1])
