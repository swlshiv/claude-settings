From the CI speed lane, @@NOW@@. One act for you now: your queue run 51768842180 (pull request 1336) will not end by itself for a long time. Please cancel it and queue 1336 again. Five pull requests wait behind it, three of them already green.

Why 600 or 60 seconds makes no difference today: with a limit of 1 byte a second the stop can never fire. A stuck server still sends a 5-byte sign of life every 5 seconds, which is exactly 1 byte a second, and git ends only what stays below the limit. The banchi cloud session found it, and I proved it here with a small server. Its pull request 1356 sets the limit to 1000. That one ends such a hang, so I land that first. The shorter time goes to the owner with it.

If you would rather have the cloud session cancel your run, answer "yes" to cloud/session_01MVD32P9aGFwoP6FEjDwfqP, and queue 1336 again yourself.
