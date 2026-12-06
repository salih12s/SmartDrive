"""Compare committed Milestone 4 results with a real RevF1 Gazebo run."""
import json
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
old = repo/'docs/learning/results/navigation'
new = Path(sys.argv[1] if len(sys.argv)>1 else 'build/navigation/validation-revf1').resolve()
out = Path(sys.argv[2] if len(sys.argv)>2 else 'docs/learning/results/revf1/comparison.json').resolve()
base = {n: json.loads((old/(n+'.json')).read_text()) for n in ('mapping','navigation')}
rev = {n: json.loads((new/(n+'.json')).read_text()) for n in ('mapping','navigation')}

def field(mode, check, key):
    return {'milestone4': base[mode]['checks'][check][key],
            'revf1': rev[mode]['checks'][check][key]}

result = {
    'source_commits': {'milestone4':'801fc41','revf1':'working branch'},
    'overall_passed': {n: {'milestone4':base[n]['passed'],'revf1':rev[n]['passed']}
                       for n in ('mapping','navigation')},
    'map_occupied_cells': field('mapping','mapped_factory','occupied'),
    'map_free_cells': field('mapping','mapped_factory','free'),
    'nominal_goal_error_m': field('navigation','nominal_goal','goal_error_m'),
    'nominal_goal_duration_s': field('navigation','nominal_goal','sim_duration_s'),
    'replanned_goal_error_m': field('navigation','replanned_goal','goal_error_m'),
    'replanned_goal_duration_s': field('navigation','replanned_goal','sim_duration_s'),
    'replan_clearance_m': field('navigation','obstacle_detected_and_route_changed','new_path_clearance_m'),
    'scan_dropout_stop_s': field('navigation','scan_dropout_stops','stop_delay_sim_s'),
    'scan_dropout_recovery_duration_s': field('navigation','scan_dropout_goal','sim_duration_s'),
    'command_max_linear_m_s': field('navigation','stamped_velocity_and_limits','max_linear_m_s'),
    'command_max_angular_rad_s': field('navigation','stamped_velocity_and_limits','max_angular_rad_s'),
    'note': 'Simulation samples, not statistical performance estimates. Run conditions and model differ.'
}
for value in result.values():
    if isinstance(value,dict) and 'milestone4' in value and all(
            isinstance(value[k],(int,float)) for k in ('milestone4','revf1')):
        value['delta_revf1_minus_m4']=round(value['revf1']-value['milestone4'],4)
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(result,indent=2)+'\n')
print(out)
