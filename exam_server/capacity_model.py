"""Transparent first-order capacity estimates; assumptions are emitted with results."""
import argparse
import json


def calculate(students, burst_seconds, save_interval, submit_window, connection_rate=None, time_wait_seconds=60, ephemeral_ports=28232, setup_queue_seconds=.05, setup_loss=0.0, syn_retry_delays=(1,3,7,15)):
    arrival=students/burst_seconds
    steady=students/save_interval
    submit_rate=students/submit_window
    # Little's Law L=lambda*W; W values are explicit scenario inputs, not measurements.
    accept_queue=arrival*setup_queue_seconds
    tw_rate=connection_rate if connection_rate is not None else arrival
    time_wait=tw_rate*time_wait_seconds
    retry_expectation=setup_loss*sum(syn_retry_delays)
    return {"assumptions":{"students":students,"burst_seconds":burst_seconds,"save_interval_seconds":save_interval,"submit_window_seconds":submit_window,"mean_handshake_queue_seconds":setup_queue_seconds,"time_wait_seconds":time_wait_seconds,"initial_syn_loss_probability":setup_loss,"syn_retry_delays_seconds":list(syn_retry_delays)},
            "arrival_rate_logins_per_second":arrival,"steady_save_rate_per_second":steady,"deadline_submit_rate_per_second":submit_rate,
            "estimated_accept_queue_occupancy":accept_queue,"little_law_requests_in_system_at_100ms_save_latency":steady*.1,
            "little_law_submissions_in_system_at_1s_latency":submit_rate*1.0,"estimated_time_wait_sockets":time_wait,
            "ephemeral_port_limit_at_time_wait_duration_per_source":ephemeral_ports/time_wait_seconds,
            "expected_added_syn_setup_delay_seconds_first_loss_approx":retry_expectation}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--students",type=int,default=2000); p.add_argument("--burst-seconds",type=float,default=60)
    p.add_argument("--save-interval",type=float,default=30); p.add_argument("--submit-window",type=float,default=5)
    p.add_argument("--connection-rate",type=float); p.add_argument("--time-wait",type=float,default=60)
    p.add_argument("--ephemeral-ports",type=int,default=28232)
    p.add_argument("--handshake-queue-seconds",type=float,default=.05); p.add_argument("--syn-loss",type=float,default=0)
    a=p.parse_args()
    if min(a.students,a.burst_seconds,a.save_interval,a.submit_window,a.time_wait)<=0 or not 0<=a.syn_loss<=1: p.error("invalid parameter")
    print(json.dumps(calculate(a.students,a.burst_seconds,a.save_interval,a.submit_window,a.connection_rate,a.time_wait,a.ephemeral_ports,a.handshake_queue_seconds,a.syn_loss),indent=2))


if __name__=="__main__":main()
