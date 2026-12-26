"""Plot the rolling run: path from above, speed and core swing.  python3 orbot_plot.py"""
import json, math, os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(H, 'roll_traj.json'))); R = json.load(open(os.path.join(H, 'roll_report.json')))
end = (R['run']['settled_at_s'] or T[-1]['t']) + 1.0
T = [s for s in T if s['t'] <= end]
t = [s['t'] for s in T]
fig = plt.figure(figsize=(15, 7.5), dpi=110); gs = fig.add_gridspec(3, 2, width_ratios=[1, 1.15])
ax = fig.add_subplot(gs[:, 0]); ax.plot([s['y'] for s in T], [s['x'] for s in T], lw=2.5, color='#c2570c')
for s in T[::20]:
    ax.add_patch(plt.Circle((s['y'], s['x']), 0.1265, fill=False, color='#555', lw=0.8))
    ax.plot([s['y'], s['y'] + 0.12 * math.sin(s['yaw'])], [s['x'], s['x'] + 0.12 * math.cos(s['yaw'])], color='#222', lw=1.2)
ax.set_aspect('equal'); ax.invert_xaxis(); ax.set_title('Path from above (circle = ball each second, tick = heading)'); ax.set_xlabel('left  <-  metres  ->  right'); ax.set_ylabel('forward, metres'); ax.grid(alpha=0.3)
a1 = fig.add_subplot(gs[0, 1]); a1.plot(t, [s['v'] for s in T], color='#1f6fb2'); a1.set_ylabel('speed  m/s'); a1.grid(alpha=0.3); a1.set_title('Speed')
a2 = fig.add_subplot(gs[1, 1]); a2.plot(t, [math.degrees(s['phi']) for s in T], color='#c2570c'); a2.axhline(0, color='#888', lw=0.6); a2.set_ylabel('core swing  deg'); a2.grid(alpha=0.3); a2.set_title('How far the weighted core swings forward (+) or back (-)')
a3 = fig.add_subplot(gs[2, 1]); a3.plot(t, [s['tauL'] for s in T], label='left'); a3.plot(t, [s['tauR'] for s in T], label='right'); a3.set_ylabel('drive torque  N m'); a3.set_xlabel('seconds'); a3.grid(alpha=0.3); a3.legend(); a3.set_title('Motor torque at each half (limit %.1f N m)' % R['ring_stall_torque_Nm'])
for a in (a1, a2, a3):
    for x, lab in ((0.6, 'spin'), (3.2, 'go'), (6.2, 'left'), (10.5, 'right'), (13.3, 'brake'), (R['run']['align_start_s'] or 0, 'align')):
        a.axvline(x, color='#999', lw=0.7, ls='--'); a.text(x + 0.05, a.get_ylim()[1], lab, fontsize=8, va='top', color='#555')
fig.tight_layout(); fig.savefig(os.path.join(H, 'progress', 'p06_roll_physics.png'))
