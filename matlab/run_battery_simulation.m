% ============================================================
% run_battery_simulation.m
% Battery Digital Twin — MATLAB Simulation Script
% ------------------------------------------------------------
% Purpose:  Simulate a 3S1P ICR18650 Li-ion pack using a
%           first-order Thévenin ECM, identical assumptions to
%           the Python backend.
%
% Requirements: MATLAB R2024b (no Simulink toolbox required)
%
% Usage:
%   Open MATLAB → navigate to this directory → run script.
%   Output CSV is saved to ../data/experiments/
%
% Model:
%   V_terminal = V_OCV(SOC) - I*R0 - V_RC
%   SOC update: Coulomb counting
%   RC update:  Zero-order hold (exact for constant I over dt)
%
% Sign convention: I > 0 = discharge, I < 0 = charge
% ============================================================

clear; clc;
fprintf('Battery Digital Twin — MATLAB Simulation\n');
fprintf('=========================================\n\n');

%% ── Configuration ─────────────────────────────────────────
cfg.series        = 3;          % number of series cells
cfg.parallel      = 1;          % number of parallel strings
cfg.capacity_Ah   = 2.0;        % cell nominal capacity [Ah]
cfg.initial_soc   = 1.0;        % initial SOC [0, 1]
cfg.duration_s    = 3600;       % simulation duration [s]
cfg.dt_s          = 1.0;        % sample interval [s]
cfg.load_profile  = 'constant_low'; % profile name

% Illustrative ECM cell parameters (ICR18650)
cfg.R0            = 0.075;      % series resistance [Ω]
cfg.R1            = 0.015;      % RC resistance [Ω]
cfg.C1            = 2500;       % RC capacitance [F]

% Noise (0 = noiseless)
cfg.noise_std_v   = 0.005;      % voltage noise std [V]
cfg.noise_std_i   = 0.010;      % current noise std [A]
cfg.rng_seed      = 42;         % reproducibility seed

%% ── Validate ──────────────────────────────────────────────
assert(cfg.capacity_Ah > 0, 'capacity_Ah must be > 0');
assert(cfg.initial_soc >= 0 && cfg.initial_soc <= 1, 'initial_soc must be in [0,1]');
assert(cfg.duration_s > 0,   'duration_s must be > 0');
assert(cfg.dt_s > 0,         'dt_s must be > 0');

rng(cfg.rng_seed);

%% ── Pack derived quantities ───────────────────────────────
pack.R0 = cfg.R0 * cfg.series / cfg.parallel;
pack.R1 = cfg.R1 * cfg.series / cfg.parallel;
pack.C1 = cfg.C1 * cfg.parallel / cfg.series;
pack.Q  = cfg.capacity_Ah * cfg.parallel;  % pack capacity [Ah]
pack.v_min = 3.0 * cfg.series;
pack.v_max = 4.2 * cfg.series;

fprintf('Pack: %dS%dP | V_nom=%.1f V | V_max=%.1f V | Q=%.1f Ah\n', ...
    cfg.series, cfg.parallel, 3.7*cfg.series, 4.2*cfg.series, pack.Q);

%% ── Build load profile ────────────────────────────────────
N = max(1, floor(cfg.duration_s / cfg.dt_s));
current_profile = build_load_profile(cfg.load_profile, N, cfg.dt_s, pack.Q);

fprintf('Load profile: %s | %d steps\n', cfg.load_profile, N);

%% ── Initialise state ──────────────────────────────────────
soc   = cfg.initial_soc;  % [0, 1]
v_rc  = 0.0;              % RC network voltage [V]

%% ── Pre-allocate output arrays ────────────────────────────
timestamp_utc   = strings(N, 1);
elapsed_s       = zeros(N, 1);
pack_voltage_V  = zeros(N, 1);
current_A       = zeros(N, 1);
power_W         = zeros(N, 1);
reference_soc_percent = zeros(N, 1);

%% ── Simulation loop ───────────────────────────────────────
tau1 = pack.R1 * pack.C1;
base_time = datetime('now', 'TimeZone', 'UTC');

fprintf('Running simulation…\n');
for k = 1:N
    I = current_profile(k);

    % Add noise
    I_meas = I + cfg.noise_std_i * randn();

    % RC update (exact ZOH)
    exp_f = exp(-cfg.dt_s / tau1);
    v_rc  = v_rc * exp_f + I * pack.R1 * (1 - exp_f);

    % SOC update (Coulomb counting)
    delta_soc = -(I * cfg.dt_s / 3600) / pack.Q;
    soc = max(0, min(1, soc + delta_soc));

    % Terminal voltage
    v_ocv  = ocv_from_soc(soc) * cfg.series;
    v_term = v_ocv - I * pack.R0 - v_rc;
    v_term = max(pack.v_min, min(pack.v_max, v_term));

    % Add voltage noise
    v_term_meas = v_term + cfg.noise_std_v * randn();
    v_term_meas = max(pack.v_min, min(pack.v_max, v_term_meas));

    % Power
    pwr = v_term_meas * I_meas;

    % Record
    t_utc = base_time + seconds((k-1) * cfg.dt_s);
    timestamp_utc(k)          = string(t_utc, 'yyyy-MM-dd''T''HH:mm:ss''Z''');
    elapsed_s(k)              = (k-1) * cfg.dt_s;
    pack_voltage_V(k)         = v_term_meas;
    current_A(k)              = I_meas;
    power_W(k)                = pwr;
    reference_soc_percent(k)  = soc * 100;

    % Progress
    if mod(k, 600) == 0
        fprintf('  Step %d/%d | SOC=%.1f%% | V=%.3f V\n', ...
            k, N, soc*100, v_term_meas);
    end
end

fprintf('Simulation complete. Final SOC = %.2f%%\n', soc*100);

%% ── Build output table ─────────────────────────────────────
T = table(timestamp_utc, elapsed_s, pack_voltage_V, current_A, power_W, ...
          reference_soc_percent);

%% ── Save CSV ──────────────────────────────────────────────
out_dir = fullfile('..', 'data', 'experiments');
if ~exist(out_dir, 'dir'), mkdir(out_dir); end

ts_str = datestr(now, 'yyyymmdd_HHMMSS');
out_file = fullfile(out_dir, sprintf('matlab_%s_%s.csv', cfg.load_profile, ts_str));
writetable(T, out_file);
fprintf('Saved CSV: %s\n', out_file);

%% ── Plot results ──────────────────────────────────────────
run_plots(T, cfg);

%% ════════════════════════════════════════════════════════════
%% Helper functions
%% ════════════════════════════════════════════════════════════

function v = ocv_from_soc(soc_frac)
% Polynomial OCV model for a single ICR18650 cell.
% V_OCV = 3.0 + 0.5*s + 1.8*s^2 - 2.5*s^3 + 1.2*s^4
% Illustrative fit; replace with measured data for accuracy.
    s = max(0, min(1, soc_frac));
    v = 3.0 + 0.5*s + 1.8*s^2 - 2.5*s^3 + 1.2*s^4;
end

function profile = build_load_profile(name, N, dt, Q_Ah)
% Build a current profile array [A] of length N.
    switch name
        case 'constant_low'
            profile = repmat(0.5 * Q_Ah, N, 1);
        case 'constant_moderate'
            profile = repmat(1.0 * Q_Ah, N, 1);
        case 'step_load'
            mid = floor(N/2);
            profile = [repmat(0.5*Q_Ah, mid, 1); repmat(1.5*Q_Ah, N-mid, 1)];
        case 'pulsed_load'
            profile = zeros(N, 1);
            on_steps  = floor(10.0 / dt);
            off_steps = floor(5.0  / dt);
            cycle = on_steps + off_steps;
            for k = 1:N
                phase = mod(k-1, cycle);
                if phase < on_steps, profile(k) = 1.0*Q_Ah; end
            end
        case 'variable_load'
            t = (0:N-1)' * dt;
            profile = (0.2 + 0.5*(1 + sin(2*pi*t/120))) * Q_Ah;
            profile = max(0, min(2*Q_Ah, profile));
        otherwise
            error('Unknown load profile: %s', name);
    end
end

function run_plots(T, cfg)
% Generate result plots.
    t = T.elapsed_s / 60;  % convert to minutes

    figure('Name', 'Battery Digital Twin — MATLAB Results', ...
           'Position', [100 100 1200 700]);

    subplot(2,3,1);
    plot(t, T.pack_voltage_V, 'b-', 'LineWidth', 1.5);
    xlabel('Time (min)'); ylabel('Voltage (V)');
    title('Pack Terminal Voltage'); grid on;

    subplot(2,3,2);
    plot(t, T.current_A, 'r-', 'LineWidth', 1.5);
    xlabel('Time (min)'); ylabel('Current (A)');
    title('Discharge Current'); grid on;

    subplot(2,3,3);
    plot(t, T.power_W, 'm-', 'LineWidth', 1.5);
    xlabel('Time (min)'); ylabel('Power (W)');
    title('Instantaneous Power'); grid on;

    subplot(2,3,4);
    plot(t, T.reference_soc_percent, 'g-', 'LineWidth', 2);
    xlabel('Time (min)'); ylabel('SOC (%)');
    title('Reference SOC (Coulomb Counting)'); grid on;
    ylim([0 100]);

    subplot(2,3,5);
    plot(t, T.pack_voltage_V, 'b-');
    xlabel('Time (min)'); ylabel('Voltage (V)');
    title(sprintf('V vs SOC | Profile: %s', cfg.load_profile)); grid on;

    subplot(2,3,6);
    text(0.05, 0.7, sprintf('Config: %dS%dP', cfg.series, cfg.parallel), ...
        'Units', 'normalized', 'FontSize', 12);
    text(0.05, 0.55, sprintf('Capacity: %.1f Ah', cfg.capacity_Ah), ...
        'Units', 'normalized', 'FontSize', 11);
    text(0.05, 0.4, sprintf('Duration: %.0f s', cfg.duration_s), ...
        'Units', 'normalized', 'FontSize', 11);
    text(0.05, 0.25, sprintf('Final SOC: %.1f%%', T.reference_soc_percent(end)), ...
        'Units', 'normalized', 'FontSize', 11, 'Color', [0 0.6 0]);
    text(0.05, 0.1, 'Data: SYNTHETIC (ECM simulation)', ...
        'Units', 'normalized', 'FontSize', 10, 'Color', [0.8 0.5 0]);
    axis off;
    title('Simulation Summary');

    sgtitle('Battery Digital Twin — MATLAB/ECM Simulation Results', 'FontSize', 14, 'FontWeight', 'bold');
end
