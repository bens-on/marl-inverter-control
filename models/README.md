# Policy checkpoints

No pretrained controller is supplied. Train on this exact feeder and feature/action schema before enabling learned control in the notebook.

Each checkpoint should include actor weights, critic weights for training resume, normalizer fitted on training only, feature ordering, action scaling, inverter IDs/ratings, feeder hash, configuration, package versions, seed, training steps, and validation metrics. Inference must load only the local actor path, use evaluation mode, and reject schema or feeder mismatches. Do not claim an unrelated pretrained policy is compatible.
