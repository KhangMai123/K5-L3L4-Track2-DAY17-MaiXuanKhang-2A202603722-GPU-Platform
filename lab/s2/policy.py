"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """Scale on backlog and approximate arrivals, with delayed scale-down."""
    current = max(MIN_WORKERS, min(MAX_WORKERS, obs.ready + obs.starting))
    cold_s = max(0.0, obs.cold_s)
    prev_t, prev_waiting, prev_ready = mem.get(
        "previous", (obs.t - DECIDE_EVERY, 0, obs.ready)
    )
    mem["previous"] = (obs.t, obs.waiting, obs.ready)

    if obs.waiting == 0:
        quiet_since = mem.setdefault("quiet_since", obs.t)
        if obs.t - quiet_since >= max(2 * DECIDE_EVERY, cold_s):
            return max(MIN_WORKERS, current - 1)
        return current

    mem.pop("quiet_since", None)
    elapsed = max(1.0, obs.t - prev_t)
    queue_growth = (obs.waiting - prev_waiting) / elapsed
    # With a backlog, approximate service over the interval at Ready capacity.
    average_ready_rate = (prev_ready + obs.ready) / 2 * obs.capacity
    arrival_rate = max(0.0, average_ready_rate + queue_growth)

    # Only Ready replicas can serve the queue during startup. Starting replicas
    # still count towards the target so a pending request is not repeated.
    ready_rate = obs.ready * obs.capacity
    projected_backlog = max(0.0, obs.waiting + (arrival_rate - ready_rate) * cold_s)
    drain_window = max(DECIDE_EVERY, cold_s)
    desired = math.ceil((arrival_rate + projected_backlog / drain_window) / obs.capacity)
    return min(MAX_WORKERS, max(current, desired))


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
