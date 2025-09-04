"""
Utility functions for Optimal Residential Energy System Sizing
Contains models for solar PV, battery storage, and NPV calculations
"""

import os
import numpy as np
import pandas as pd


def load_data(file_name=None, file_loc=None, delim=','):
    """Load data from CSV file"""
    data = file_loc if file_loc is not None else os.path.join(f'{file_name}')
    df = pd.read_csv(data, delimiter=delim)
    return df


# Solar PV Model Functions
def calc_Tc(ta, gt, h):
    """Calculate cell temperature"""
    return ta + (h * gt)


def calc_eta_pv(tc, gt, beta, tcref, gamma, gref, etaref):
    """Calculate PV efficiency"""
    a = 1 - (beta * (tc - tcref))
    b = gamma * np.log(gt / gref)
    return (etaref * (a + b))


def set_eta_pv(sol_df, pdata):
    """Set PV efficiency for solar dataframe"""
    sol_par = sol_df.copy()
    sol_par = sol_par.reset_index()
    
    gt1 = sol_par[(sol_par['G_t'] > 0)].copy()
    gt1.loc[:,'eta_pv'] = np.vectorize(calc_eta_pv)(
        gt1['T_c'], gt1['G_t'], pdata.beta, pdata.T_cref, pdata.gamma, pdata.G_ref, pdata.eta_ref)
    gt2 = gt1[['index','eta_pv']]
    all_params = pd.merge(sol_par, gt2, on='index', how='left').fillna(0).drop('index', axis=1)
    return all_params


def calc_P_pv(gt, eta, alpha, cap_pv):
    """Calculate PV power output"""
    return (cap_pv * gt * eta) / (1000 * alpha)


def set_solar_model(weather, load, pdata):
    """Set up the complete solar model"""
    sol_par = weather[['Ta','G_Gk']].copy()
    sol_par.columns = ['T_a','G_t'] 
    sol_par.loc[:,'T_c'] = np.vectorize(calc_Tc)(sol_par['T_a'], sol_par['G_t'], pdata.h)
    all_params = set_eta_pv(sol_par, pdata)
    all_params['HH'] = load
    
    return all_params


def add_load_and_sol_power(params, pdata, CAP_PV):
    """Add load and solar power calculations to parameters"""
    all_params = params.copy()
    all_params.loc[:,'P_pv'] = np.vectorize(calc_P_pv)(all_params['G_t'], all_params['eta_pv'], pdata.alpha, CAP_PV)
    all_params['P_req'] = all_params['HH'] - all_params['P_pv']
    
    return all_params


# Battery Model Functions
def calc_P_b(preq, eta_b, cap_b):
    """Calculate battery power and state of charge"""
    pb = []
    soc = []
    if cap_b > 0:
        for i in range(len(preq)):
            a = 60 * cap_b
            soc_prev = soc[i-1] if i > 0 else 1      
            prq = preq[i]
            if prq < 0:
                b = ((1-soc_prev)*a)/eta_b
                pb.append(-(min(a, b, -prq)))
            else:
                b = soc_prev * a * eta_b
                pb.append(min(a, b, prq))    
  
            if pb[i] > 0:
                soc.append(max(soc_prev - (pb[i] / (a*eta_b)), 0))
            else:
                soc.append(max(soc_prev - ((pb[i] * eta_b)/a), 0))
    else:
        pb = np.zeros(len(preq))
        soc = np.zeros(len(preq))
        
    return pb, soc 


def set_bat_model(params, pdata, CAP_B):
    """Set up the complete battery model"""
    all_params = params.copy()
    pb, soc = calc_P_b(params['P_req'], pdata.eta_B[0], CAP_B)
    all_params.loc[:,'P_b'] = pb
    all_params.loc[:,'soc'] = soc
    all_params.loc[:,'P_d'] = all_params['P_req'] - all_params['P_b']
    
    return all_params


# NPV Calculation Functions
def calc_NPV(params, pdata, CAP_PV, CAP_B, verbose=False):
    """Calculate Net Present Value"""
    all_params = params.copy()
    all_params = all_params.round(3)
    E_HH = sum(all_params['HH'])/60
    E_PV = -sum(all_params[all_params['P_d']<0]['P_d'])/60
    E_D = sum(all_params[all_params['P_d']>0]['P_d'])/60
    
    rev = (E_PV*pdata.p_FI) + ((E_HH-E_D) * pdata.p_EL)
    inv_pv = pdata.c_PV * CAP_PV
    inv_b  = pdata.c_B * CAP_B
    inv_mpv = pdata.c_MPV * inv_pv
 
    if verbose:
        print(f'CAP_PV: {CAP_PV}\nCAP_B: {CAP_B}\nR:{rev[0]}')
    
    return -(inv_pv+inv_b) + sum([(rev-inv_mpv)/((1+pdata.i_INV)**i) for i in range(1,21)])


# Model Assembly Functions
def set_model(load_file, param_file, weather_file, stoch=False):
    """Assemble the complete model"""
    # The argument stoch is used as a flag for the stochastic testing
    # for normal operation use the default False value for this argument
    if stoch:
        load = load_file['Load']
    if not stoch:
        load = load_data(load_file)['Load']
    weather = load_data(weather_file)
    pdata = load_data(param_file, delim=';')
    pdata = pdata.set_index('Parameter').T
    
    params = set_solar_model(weather, load, pdata)
    return params, pdata


def NPV_value(params, pdata, CAP_PV, CAP_B, verbose=False):
    """Calculate NPV value for given capacities"""
    params = add_load_and_sol_power(params, pdata, CAP_PV)
    params = set_bat_model(params, pdata, CAP_B)
    
    NPV = calc_NPV(params, pdata, CAP_PV, CAP_B, verbose=verbose)[0]
    if verbose:
        print(f'NPV: {NPV}\n')
    return NPV


def objective_function(caps, base_params, pdata):
    """Objective function for optimization (returns negative NPV for minimization)"""
    cpv, cb = caps
    return -NPV_value(base_params, pdata, cpv, cb)
