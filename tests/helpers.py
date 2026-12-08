from mcgen import post
from mcgen.legend import DOOR, DOWN, UP, VOID, WALL
from mcgen.pipeline import generate


def check_valid(tc, name, seed, **params):
    res = generate(name, seed, **params)
    g = res.grid
    tc.assertEqual((g.width, g.height), (80, 70))
    tc.assertTrue(post.is_connected(g), seed)
    tc.assertGreater(res.floor_pct, 10.0, seed)
    tc.assertEqual(g.count({UP}), 1, seed)
    tc.assertEqual(g.count({DOWN}), 1, seed)
    for x in range(g.width):
        tc.assertFalse(g.passable(x, 0) or g.passable(x, g.height - 1), seed)
    for y in range(g.height):
        tc.assertFalse(g.passable(0, y) or g.passable(g.width - 1, y), seed)
    solid = lambda x, y: g[x, y] in (WALL, VOID)  # noqa: E731
    for x, y in g.coords():
        if g[x, y] == DOOR:
            framed = (solid(x, y - 1) and solid(x, y + 1)) or (solid(x - 1, y) and solid(x + 1, y))
            tc.assertTrue(framed, (seed, x, y))
    return res
