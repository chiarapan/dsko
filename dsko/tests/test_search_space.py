import pytest

from dsko.common.search_space import SearchSpace


def test_search_space_initialization():
    names = ["param1", "param2"]
    defaults = [0.5, 1.5]
    min_bounds = [0.0, 1.0]
    max_bounds = [1.0, 2.0]

    search_space = SearchSpace(names, defaults, min_bounds, max_bounds)

    assert search_space.names == names
    assert search_space.defaults == defaults
    assert search_space.min_bounds == min_bounds
    assert search_space.max_bounds == max_bounds


def test_search_space_initialization_invalid_lengths():
    names = ["param1"]
    defaults = [0.5, 1.5]
    min_bounds = [0.0]
    max_bounds = [1.0, 2.0]

    with pytest.raises(AssertionError):
        SearchSpace(names, defaults, min_bounds, max_bounds)


def test_search_space_initialization_invalid_bounds():
    names = ["param1", "param2"]
    defaults = [0.5, 1.5]
    min_bounds = [0.0, 2.0]
    max_bounds = [1.0, 2.0]

    with pytest.raises(AssertionError):
        SearchSpace(names, defaults, min_bounds, max_bounds)


def test_search_space_append():
    search_space = SearchSpace()

    search_space.append("param1", 0.5, 0.0, 1.0)

    assert search_space.names == ["param1"]
    assert search_space.defaults == [0.5]
    assert search_space.min_bounds == [0.0]
    assert search_space.max_bounds == [1.0]


def test_search_space_append_invalid_bounds():
    search_space = SearchSpace()

    with pytest.raises(AssertionError):
        search_space.append("param1", 0.5, 0.6, 1.0)


def test_search_space_append_duplicate_name():
    search_space = SearchSpace(["param1"], [0.5], [0.0], [1.0])

    with pytest.raises(AssertionError):
        search_space.append("param1", 0.6, 0.0, 1.0)


def test_search_space_iteration():
    names = ["param1", "param2"]
    defaults = [0.5, 1.5]
    min_bounds = [0.0, 1.0]
    max_bounds = [1.0, 2.0]

    search_space = SearchSpace(names, defaults, min_bounds, max_bounds)

    for i, (name, default, min, max) in enumerate(search_space):
        assert name == names[i]
        assert default == defaults[i]
        assert min == min_bounds[i]
        assert max == max_bounds[i]


def test_search_space_length():
    names = ["param1", "param2"]
    defaults = [0.5, 1.5]
    min_bounds = [0.0, 1.0]
    max_bounds = [1.0, 2.0]

    search_space = SearchSpace(names, defaults, min_bounds, max_bounds)

    assert len(search_space) == 2
