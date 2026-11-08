"""Step load profile for the scaling experiments.

Runs the same VideoStreamingUser as locustfile.py, but increases the number of
users in steps instead of using a fixed number, then stops on its own:

    users
      ^          ____
      |     ____|
      |____|
      +------------------> time   (STEPS steps of STEP_TIME seconds)

Configure with environment variables:
    STEP_USERS  users added per step         (default 10)
    STEP_TIME   seconds per step             (default 60)
    STEPS       number of steps              (default 6)
"""
import os

from locust import LoadTestShape

from locustfile import VideoStreamingUser  # noqa: F401  (the user class to run)

STEP_USERS = int(os.getenv("STEP_USERS", "10"))
STEP_TIME = int(os.getenv("STEP_TIME", "60"))
STEPS = int(os.getenv("STEPS", "6"))


class StepLoad(LoadTestShape):
    def tick(self):
        run_time = self.get_run_time()
        if run_time >= STEPS * STEP_TIME:
            return None                           # stop the test
        step = int(run_time // STEP_TIME) + 1
        return step * STEP_USERS, STEP_USERS      # (users, spawn rate per second)
