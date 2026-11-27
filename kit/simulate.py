"""GD-1 toy stream forward model of Price-Whelan & Bonaca (2018), author recipe in gala 0.3.

Changeable: where on the fitted orbit the progenitor sits today (phi1, deg) and how long ago
it finished dissolving (Myr). Everything else (potential, orbit fit, mass-loss law, particle
release) is the author's notebook path as audited on 2026-09-27.
"""
import json
import os
import time
from pathlib import Path
import numpy as np
from scipy.interpolate import InterpolatedUnivariateSpline  # used by the author's likelihood cell
import astropy.coordinates as coord
import astropy.units as u
from astropy.io import ascii
from astropy.table import Table
import gala.coordinates as gc
import gala.dynamics as gd
from gala.dynamics import mockstream
import gala.potential as gp
from gala.units import galactic

KIT = Path(__file__).resolve().parent
# The author's repository (github.com/adrn/GD1-DR2, commit 106b629); its notebook cells run as written.
REPO = Path(os.environ.get('GD1_DR2_REPO', str(KIT.parent/'external/GD1-DR2')))
PHI1_RANGE = (-60., 0.)
T_END_RANGE = (20., 1500.)
FRAME = coord.Galactocentric(galcen_distance=8*u.kpc, z_sun=0*u.pc)
_state = {}


def mad_std(x):
    return 1.5 * np.median(np.abs(np.median(x)-x))


def _setup():
    if _state:
        return _state
    cells = json.loads((REPO/'notebooks/4-orbit-fit-model-stream.ipynb').read_text())['cells']
    track = Table.read(str(KIT/'inputs/stream_track_recomputed.ecsv'))
    pot = gp.CCompositePotential(
        disk=gp.MiyamotoNagaiPotential(m=5.5e10, a=3., b=.28, units=galactic),
        bulge=gp.HernquistPotential(m=4e9, c=1., units=galactic),
        nucleus=gp.HernquistPotential(m=0., c=.07, units=galactic),
        halo=gp.NFWPotential(m=7e11, r_s=15.62, c=.95, units=galactic))
    ham = gp.Hamiltonian(pot)
    ns = dict(globals(), track=track)
    for i in (3, 4, 5, 7):
        exec(compile(''.join(cells[i]['source']), 'author_cell_{}'.format(i), 'exec'), ns)
    x = np.load(str(KIT/'inputs/orbit_fit_parameters.npy'))
    objective = float(-ns['ln_likelihood'](x, ns['phi1_0'], ns['data'], ham, ns['gc_frame']))
    assert abs(objective-97.06228407475639) < 1e-5, objective
    phi2, d, pm1, pm2, vr = x
    c = gc.GD1(phi1=ns['phi1_0'], phi2=phi2*u.deg, distance=d*u.kpc,
               pm_phi1_cosphi2=pm1*u.mas/u.yr, pm_phi2=pm2*u.mas/u.yr,
               radial_velocity=vr*u.km/u.s)
    w0 = gd.PhaseSpacePosition(c.transform_to(ns['gc_frame']).cartesian)
    fit_orbit = ham.integrate_orbit(w0, dt=ns['dt'], n_steps=120)
    model = fit_orbit.to_coord_frame(gc.GD1, galactocentric_frame=ns['gc_frame'])
    _state.update(track=track, ham=ham, fit_orbit=fit_orbit, gc_frame=ns['gc_frame'],
                  orbit_phi1=model.phi1.wrap_at(180*u.deg).degree)
    return _state


def simulate(phi1_prog, t_end_myr, seed):
    """Return (N, 6) galactocentric x,y,z [kpc], vx,vy,vz [km/s] for one release realization."""
    if not (PHI1_RANGE[0] <= phi1_prog <= PHI1_RANGE[1] and T_END_RANGE[0] <= t_end_myr <= T_END_RANGE[1]):
        raise ValueError('parameters outside allowed range')
    s = _setup()
    i = np.abs(s['orbit_phi1']-phi1_prog).argmin()
    prog_w0 = s['fit_orbit'][i][0]
    orbit = s['ham'].integrate_orbit(prog_w0, dt=-.5, t1=0*u.Myr, t2=-4*u.Gyr)[::-1]
    t_disrupt = -float(t_end_myr)*u.Myr
    n_times = int((orbit.t < t_disrupt).sum())
    mass = np.concatenate((np.linspace(1e5, 2e3, n_times), np.zeros(len(orbit.t)-n_times)))*u.Msun
    stream = mockstream.dissolved_fardal_stream(s['ham'], orbit, prog_mass=mass,
                                                t_disrupt=t_disrupt, release_every=1, seed=int(seed))
    n_trim = int(abs(t_disrupt/(orbit.t[1]-orbit.t[0])))
    if n_trim:  # with t_end = 0 nothing was released after disruption
        stream = stream[:-2*n_trim]
    out = np.hstack((stream.pos.xyz.to(u.kpc).value.T, stream.vel.d_xyz.to(u.km/u.s).value.T))
    assert np.isfinite(out).all()
    return out


def observables(particles):
    """The author's Figure 2 binning (notebook cell 14) for one particle set."""
    s = _setup()
    track = s['track']
    w = gd.PhaseSpacePosition(pos=particles[:, :3].T*u.kpc, vel=particles[:, 3:].T*u.km/u.s)
    g = w.to_coord_frame(gc.GD1, galactocentric_frame=FRAME)
    phi1 = g.phi1.wrap_at(180*u.deg).degree
    phi2 = g.phi2.to(u.deg).value
    pm1 = g.pm_phi1_cosphi2.to(u.mas/u.yr).value
    pm2 = g.pm_phi2.to(u.mas/u.yr).value
    n = len(track)
    count = np.zeros(n); med_phi2 = np.full(n, np.nan); width = np.full(n, np.nan)
    med_pm1 = np.full(n, np.nan); med_pm2 = np.full(n, np.nan)
    for k, c in enumerate(np.asarray(track['phi1'])):
        sel = (phi1 > c-2.) & (phi1 <= c+2.) & (np.abs(phi2) < 3.)
        count[k] = sel.sum()
        if count[k] >= 5:
            med_phi2[k] = np.median(phi2[sel]); width[k] = mad_std(phi2[sel])
            med_pm1[k] = np.median(pm1[sel]); med_pm2[k] = np.median(pm2[sel])
    density = count/(2*3.*4.)
    peak = density.max()
    density = density/peak*np.asarray(track['density']).max() if peak > 0 else density
    return dict(phi1=np.asarray(track['phi1']), count=count, density=density, phi2=med_phi2,
                width=width, pm1=med_pm1, pm2=med_pm2)


def run(phi1_prog, t_end_myr, seeds):
    started = time.time()
    reps = [observables(simulate(phi1_prog, t_end_myr, seed)) for seed in seeds]
    keys = ('density', 'phi2', 'width', 'pm1', 'pm2', 'count')
    mean = {k: np.nanmean([r[k] for r in reps], axis=0) for k in keys}
    return mean, reps, time.time()-started

