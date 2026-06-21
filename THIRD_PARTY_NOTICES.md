# Third-Party Notices

## UAV-VLPA

- Repository: https://github.com/Sautenich/UAV-VLPA
- Reviewed revision: `8f37a634bd8a17f8d5485031645977cfcf227f18`
- Copyright: Copyright (c) 2025 Oleg Sautenkov
- License: MIT

SkyPatrol Agent adopts UAV-VLPA's published pipeline idea: vision-language landmark grounding, TSP local-search waypoint ordering, and A* obstacle avoidance. The lightweight implementation in `src/tools/vlpa_adapter.py` was rewritten around SkyPatrol's typed tool contracts and does not copy the upstream heavyweight Molmo/OpenAI runtime.

The upstream MIT license permits use, modification, and distribution. Its copyright and permission notice are reproduced below:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files, to deal in the Software without restriction, subject to inclusion of the copyright and permission notice. The software is provided without warranty.

For the full license text, see the upstream `LICENSE` file at the repository link.
