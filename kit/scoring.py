"""Fixed scoring of a model stream against a GD-1 track (PW2018 Figure 2 observables).

Search bins and held-out bins alternate along the stream. Density uses the author's
peak normalization. Uncertainties always come from the observed track. A bin the target
populates but the model does not is penalized, not skipped.
"""
import numpy as np

CHANNELS = ('density', 'phi2', 'pm1', 'pm2')
MISSING_Z = 5.0
REL_DENSITY_FLOOR = 0.15


def observed(track, target=None):
    d = np.asarray(track['density'])
    n = np.asarray(track['n']); nb = np.asarray(track['n_back'])
    sig_d = np.sqrt(n+nb)/(2*3.*4.)
    sig_d = np.sqrt(sig_d**2 + (REL_DENSITY_FLOOR*d.max())**2)
    obs = dict(
        density=(d, sig_d),
        phi2=(np.asarray(track['phi2']), np.asarray(track['w'])),
        pm1=(np.asarray(track['pm_phi1_cosphi2']), np.asarray(track['pm_phi1_cosphi2_error'])),
        pm2=(np.asarray(track['pm_phi2']), np.asarray(track['pm_phi2_error'])))
    if target is not None:
        obs = {ch: (np.asarray(target[ch], float), obs[ch][1]) for ch in CHANNELS}
    obs['phi1'] = np.asarray(track['phi1'])
    return obs


def split_masks(n):
    idx = np.arange(n)
    return dict(search=idx % 2 == 0, heldout=idx % 2 == 1)


def _z(model, value, sigma):
    with np.errstate(invalid='ignore'):
        z = (np.asarray(model, float)-value)/sigma
    z = np.where(np.isfinite(value), np.where(np.isfinite(z), z, MISSING_Z), 0.)
    return np.clip(z, -MISSING_Z, MISSING_Z)


def score(model, track, mask, target=None):
    obs = observed(track, target)
    out = {ch: float(np.sqrt(np.mean(_z(model[ch], *obs[ch])[mask]**2))) for ch in CHANNELS}
    out['total'] = float(np.mean([out[ch] for ch in CHANNELS]))
    return out


def residual_table(model, track, mask, target=None):
    obs = observed(track, target)
    z = {ch: _z(model[ch], *obs[ch]) for ch in CHANNELS}
    return [dict(phi1=float(obs['phi1'][k]), **{ch: round(float(z[ch][k]), 2) for ch in CHANNELS})
            for k in np.flatnonzero(mask)]

