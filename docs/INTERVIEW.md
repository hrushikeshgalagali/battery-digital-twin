# Interview guide
**60 seconds:** Our team built a battery digital twin to compare a model-based SoC reference with a trained CNN-BiLSTM estimate. A first-order RC model simulates pack response to changing loads. The network receives 50 samples of voltage, current and temperature. Two convolution blocks learn local patterns and bidirectional LSTM layers represent temporal relationships inside the window. The backend exposes the estimated and reference values, and the dashboard visualizes them. In a newly executed short simulation, the MAE was 1.78 percentage points; this was not physical validation.

- Why Coulomb counting? Integrate current over time relative to capacity, but error accumulates and depends on initial SoC.
- What does the first-order RC circuit model? Ohmic voltage drop and slower polarization.
- Why CNN and BiLSTM? Local signal patterns plus context within a fully observed time window.
- Why normalize? Features have different units/scales. Reuse training scaler at inference.
- What does negative R² mean? The regression is worse than predicting the reference mean for that particular dataset.
- SoH? Remaining capacity relative to rated/initial capacity; not executable in this particular archive.
- Key files: battery_model.py, experiment_runner.py, model_loader.py, validation/metrics.py, tools/verify.py.
- Next steps: acquire original data/splits, compare against physical reference, test Keras parity, validate over complete cycles, report uncertainty.
