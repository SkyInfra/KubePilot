:- use_module(library(http/json)).
:- dynamic link/2, fact/2.

depends(A, B) :- reachable(A, B, [A]).
reachable(A, B, Seen) :- link(A, B), \+ memberchk(B, Seen).
reachable(A, B, Seen) :-
    link(A, C), \+ memberchk(C, Seen), reachable(C, B, [C|Seen]).

hypothesis(S, image_fetch_failure) :- fact(S, 'ImagePullBackOff').
hypothesis(S, memory_exhaustion) :- fact(S, 'OOMKilled').
hypothesis(S, repeated_start_failure) :- fact(S, 'CrashLoopBackOff').
hypothesis(S, replica_configuration) :-
    fact(S, replica_shortfall), fact(S, scaled_below_baseline).
hypothesis(S, dependency_outage) :-
    depends(S, P), fact(P, replica_shortfall).

register_link([A, B]) :- assertz(link(A, B)).
register_fact([A, B]) :- assertz(fact(A, B)).
main :-
    json_read_dict(current_input, Input, [value_string_as(atom)]),
    maplist(register_link, Input.links), maplist(register_fact, Input.facts),
    findall(_{service:S, hypothesis:H}, hypothesis(S, H), Findings),
    findall(_{consumer:S, provider:P}, depends(S, P), Paths),
    sort(Findings, Unique), sort(Paths, UniquePaths),
    json_write_dict(current_output, _{hypotheses:Unique, dependencies:UniquePaths}).
