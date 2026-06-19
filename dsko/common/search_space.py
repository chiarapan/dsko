from tabulate import tabulate


class SearchSpace:
    """
    Class to store the search space for the optimization.
    """

    def __init__(
        self,
        names: list[str] = [],
        defaults: list[float] = [],
        min_bounds: list[float] = [],
        max_bounds: list[float] = [],
    ):
        l1, l2, l3, l4 = len(names), len(defaults), len(min_bounds), len(max_bounds)
        assert l1 == l2 == l3 == l4, f'Lengths of all lists must be equal!\nCheck them carefully {l1}, {l2}, {l3}, {l4}'

        for _lower, _def, _top in zip(min_bounds, defaults, max_bounds, strict=True):
            msg = "Lower bound must be smaller than default value, which must be smaller than top bound! {}, {}, {}"
            assert _lower < _def < _top, msg.format(_lower, _def, _top)

        self.names = names
        self.defaults = defaults
        self.min_bounds = min_bounds
        self.max_bounds = max_bounds

    def append(self, name: str, default: float, min: float, max: float):
        assert min < max, f'Lower bound must be smaller than top bound! {min}, {max}'
        assert min < default < max, f'Default value must be within the bounds! {min}, {default}, {max}'
        assert name not in self.names, f'Name {name} is already in the search space!'

        self.names.append(name)
        self.defaults.append(default)
        self.min_bounds.append(min)
        self.max_bounds.append(max)

    def __str__(self):
        headers = ['Name', 'Default', 'Min', 'Max']
        data = list(zip(self.names, self.defaults, self.min_bounds, self.max_bounds, strict=True))
        return tabulate(data, headers=headers, tablefmt='grid')

    def __iter__(self):
        yield from zip(self.names, self.defaults, self.min_bounds, self.max_bounds, strict=True)

    def __len__(self):
        return len(self.names)
