"""Replay a selected whole-day split; reserved final data require an explicit flag."""
from pathlib import Path
import sys,json,argparse,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from grid_controller.lv12_profiles import read_profiles,replay_day


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profiles',type=Path)
    parser.add_argument('--split',default='development')
    parser.add_argument('--include-reference',action='store_true')
    parser.add_argument('--allow-final-evaluation',action='store_true')
    parser.add_argument('--output',type=Path,default=ROOT/'results/lv12/profile_replay.json')
    args=parser.parse_args()
    if args.split=='reserved_final' and not args.allow_final_evaluation:parser.error('Freeze the study before explicitly enabling final evaluation')
    profiles=read_profiles(args.profiles)
    if args.split not in profiles['splits']:parser.error('Unknown split')
    policies=['unity','volt_var','volt_watt','combined','fixed_q_-1.0','fixed_q_+1.0']
    if args.include_reference:policies.append('centralized')
    runs=[]
    for day in profiles['days']:
        if day['id'] not in profiles['splits'][args.split]:continue
        for policy in policies:
            run=replay_day(day,policy);runs.append(run)
            print(day['id'],policy,run['summary'],flush=True)
            # Save completed runs progressively; incomplete study remains explicit.
            payload=dict(complete=False,profile_sha256=hashlib.sha256(args.profiles.read_bytes()).hexdigest(),
                         provenance=profiles['provenance'],split=args.split,
                         interval_semantics='piecewise-constant start-held inputs, explicit duration; static equilibrium per interval, previous native controller state retained within day',
                         availability_basis='Separate nominal-240-V unity-PF AC probe with matching supplied PV conversion/cut-in settings',runs=runs)
            args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
    payload['complete']=True;args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
