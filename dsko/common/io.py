import csv
from dataclasses import dataclass, field
from pathlib import Path
from pprint import pprint as pp

import numpy as np
from tabulate import tabulate

from dsko.common.params import DftbAtomsParameters
from dsko.common.targets import Targets

DEFAULT_OUT_FILE = 'out.dat'


@dataclass
class AllResults:
    '''
    Class to store the results of the optimization.
    '''

    total_costs: list[float] = field(default_factory=list)
    individual_costs: list[dict[str, float]] = field(default_factory=list)
    params: list[dict[str, float]] = field(default_factory=list)
    calc_dirs: list[Path] = field(default_factory=list)
    steps: list[int] = field(default_factory=list)

    def append(self, total_cost: float, costs: dict[str, float], step: int, params: dict[str, float], calc_dir: Path):
        '''
        Append the results of the optimization.

        Parameters:
            params (Dict[param_name, value]): The parameters of the optimization.
            costs (Dict[cost_name, value]): The costs of the optimization.
            calc_dir (Path): The calculation directory.
        '''
        assert total_cost >= 0, f'The total cost is negative: {total_cost}!'
        for ind_cost in costs.values():
            assert ind_cost >= 0, f'The individual cost is negative: {ind_cost}!'
        self.params.append(params)
        self.total_costs.append(total_cost)
        self.steps.append(step)
        self.individual_costs.append(costs)
        self.calc_dirs.append(calc_dir)

    def best(self) -> tuple[float, dict[str, float], int, dict[str, float], Path]:
        '''
        Return the best parameters from the optimization.

        Returns:
            dict: The best parameters.
        '''
        id = np.argmin(self.total_costs)
        return self.total_costs[id], self.individual_costs[id], self.steps[id], self.params[id], self.calc_dirs[id]

    def best_folder(self):
        '''
        Return the best calculation folder from the optimization.
        '''
        return self.best()[-1]

    def print_best(self):
        '''
        Print the best parameters from the optimization.
        '''
        total_cost, costs, step, params, calc_dir = self.best()
        pp('=' * 40)
        pp(f'Best cost function: {total_cost}')
        pp('Individual costs:')
        for name, cost in costs.items():
            pp(f'{name}: {cost}')
        pp('-' * 40)
        pp(f'Step: {step}')
        pp(f'Calculation folder: {calc_dir.name}')
        pp('Best parameter:')
        for name, value in params.items():
            pp(f'{name}: {value}')
        pp('-' * 40)


class IOEngine:
    '''
    Class to write the output file
    '''

    def __init__(self, cost_names: list[str], targets: Targets, outdir: Path) -> None:
        self.outdir = Path(outdir)
        self.outdir.mkdir(parents=True, exist_ok=True)
        self.targets: Targets = targets

        self.out_file = self.outdir / DEFAULT_OUT_FILE
        self.csv_out_file = self.outdir / 'results.csv'
        self.out = open(self.out_file, 'w')
        self.csv_out = open(self.csv_out_file, mode='w', newline='')

        # Total cost + individual costs
        for name in cost_names:
            assert name.startswith('cost_'), f'Cost name {name} is not correct!'
        self.individual_costs_names = cost_names
        self.columns = ['cost_total'] + self.individual_costs_names
        self.columns += ['step']  # Step number
        for el in self.targets.elements:
            self.columns.extend(self.targets.params_names(el))
        self._headers = self.columns + ['calc_dir']
        csv.writer(self.csv_out).writerow(self._headers)
        self.csv_out.flush()
        self.out.write('      '.join(self._headers) + '\n')
        self.out.flush()

    def write(self, step: int, params: DftbAtomsParameters, costs: list[float], calc_dir: Path):
        '''
        Write the results of the optimization to the output file.
        '''
        assert len(costs) == len(self.individual_costs_names), 'Costs length is not equal to the number of systems!'
        # total cost, individual costs, parameters, calc_dir
        row = [f'{np.sum(costs):6.8f}'] + [f'{cost:6.8f}' for cost in costs]
        row += [f'{step:4d}']  # Step number
        for el in self.targets.elements:
            row += [f'{x:6.8f}' for x in self.targets.params_values(params[el])]
        csv.writer(self.csv_out).writerow(row + [f'{calc_dir}'])
        self.csv_out.flush()

        formatted_row = tabulate([row + [f'{calc_dir.name}']], headers=self._headers, tablefmt='plain').split('\n')[1]
        self.out.write(formatted_row + '\n')
        self.out.flush()

    def flush(self):
        self.csv_out.flush()
        self.out.flush()

    def __del__(self):
        self.csv_out.close()
        self.out.close()

    def read_all_results(self) -> AllResults:
        assert Path(self.csv_out_file).is_file(), f'File {self.csv_out_file} does not exist!'
        with open(self.csv_out_file) as f:
            reader = csv.reader(f)
            headers = next(reader)

            N_costs = len(self.individual_costs_names)
            for column_name in headers[: N_costs + 1]:
                assert column_name.startswith('cost_'), f'Column {column_name} is not a cost column!'

            results = AllResults()
            for row in reader:
                total_cost, calc_fold = float(row[0]), Path(row[-1])
                step: int = int(row[N_costs + 1])  # Step number
                individual_costs = {
                    name: float(cost)
                    for name, cost in zip(self.individual_costs_names, row[1 : 1 + N_costs], strict=True)
                }
                params = {h: float(v) for h, v in zip(headers[1 + N_costs : -1], row[1 + N_costs : -1], strict=True)}
                results.append(
                    total_cost=total_cost, costs=individual_costs, step=step, params=params, calc_dir=calc_fold
                )
        return results
