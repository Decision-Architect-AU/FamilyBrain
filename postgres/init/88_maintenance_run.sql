-- What a maintenance task found each time it ran.
--
-- config.maintenance_throttle says *when* a task last ran and nothing else, so
-- a task that ran and found nothing cannot be told apart from one that ran and
-- failed every call. spot_check was exactly that: it ran nightly, printed its
-- counts to a container log that a restart wipes, and logged no finding for
-- five days. Whether that meant "all agreed" or "all failed" was unknowable.
--
-- One row per run, for the tasks that opt in (they call _record_run). Not
-- every task: the cycle runs every five minutes and most tasks have nothing
-- worth keeping, so logging all of them would be ~11k rows a day of noise.

CREATE TABLE IF NOT EXISTS config.maintenance_run (
    id         bigserial PRIMARY KEY,
    task_name  text        NOT NULL,
    ran_at     timestamptz NOT NULL DEFAULT now(),
    result     jsonb       NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_maintenance_run_task
    ON config.maintenance_run (task_name, ran_at DESC);
