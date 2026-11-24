# Draft follow-up — not sent

To: Rachana Subedi
CC: Professor Hansen
Subject: Follow-up on 12-house model: voltage monitoring and daily profile data

Dear Rachana,

Thank you for sharing the 12-house OpenDSS model and supporting papers. I have imported the model and begun reproducing the conventional inverter-control cases before introducing a learned controller.

I would appreciate your guidance on two points:

1. **Household voltage monitoring.** I am using OpenDSSDirect.py 0.9.4 with DSS C-API 0.14.5. In the supplied file, CalcVoltageBases precedes the household definitions, leaving their engine voltage bases unset after compilation. With the original InvControl definitions at 20% nominal household demand and full irradiance, Volt–VAR does not converge and Volt–Watt leaves the high household voltage essentially unchanged. Recalculating voltage bases alone did not resolve this. Creating one control per PV with MonBus=[Hn.1.2] and MonBusesVBase=[240], while retaining the original curves and damping settings, produced converged line-to-line control responses. Is this consistent with the intended configuration? Could you share the simulator/version and a reference voltage/P/Q output so I can verify the adaptation? I have preserved your original DSS file unchanged.

2. **Daily input profiles.** Could you share the per-house load and irradiance or PV-output arrays used for the 24-hour comparison in “Grid Support Capacity Estimation of DERs using Spatiotemporally Downscaled Solar Irradiance”? The files I have contain the model and papers, but no profile arrays. Timestamps, time zone, interval length, units, house mapping, and whether PV values represent irradiance, DC power, or available AC power would help me reproduce the study correctly. Please also let me know any restrictions on including the data in a course submission.

I am reporting the paper's 1.058 pu discussion separately from the project's 1.05 pu study limit. Could you confirm the intended voltage criterion for reproduction, the transformer rating interpretation, and whether conductor ampacities are available?

Thank you for your help. I can provide the diagnostic output or meet briefly if that would be easier.

Best regards,
Alex Benson
