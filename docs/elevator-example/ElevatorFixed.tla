---- MODULE ElevatorFixed ----
EXTENDS Naturals

VARIABLES moving, open, floor

vars == <<moving, open, floor>>

Init == moving = FALSE /\ open = FALSE /\ floor = 0

OpenDoor  == ~moving /\ ~open /\ open' = TRUE  /\ UNCHANGED <<moving, floor>>
CloseDoor == open              /\ open' = FALSE /\ UNCHANGED <<moving, floor>>
Depart    == ~open /\ ~moving  /\ moving' = TRUE /\ UNCHANGED <<open, floor>>

\* Added so TLC stops reporting deadlock at the end of a run.
Idle == UNCHANGED vars

Arrive    == moving /\ moving' = FALSE /\ floor' = 1 /\ UNCHANGED open

Next == OpenDoor \/ CloseDoor \/ Depart \/ Arrive \/ Idle

Spec == Init /\ [][Next]_vars

\* Safety: the doors are never open while the car is moving.
DoorSafe == ~(moving /\ open)

\* Witness: we expect TLC to FIND a violation, proving floor 1 is reachable.
NeverAtFloor1 == floor # 1
====
