graph LR
    subgraph Screens
        S1["Plan Setup"]
        S2["Plan Results: schedule, exports, saved plans"]
        S3["Map"]
        S4["Route check"]
        S5["Print"]
        S6["Feedback"]
        S7["Settings"]
    end

    subgraph Data
        EV(Event)
        LG(Leg)
        CR(Course)
        MK(Mark)
        PL(Place)
        BT(BoatType)
        PS(PolarSet)
        BP(BoatProfile)
        SA(Sail)
        SP(SavedPlan)
    end

    S1 --> EV
    S1 --> LG
    S1 --> CR
    S1 --> MK
    S1 --> BT
    S1 --> PS
    S1 --> BP
    S1 --> SA
    S2 --> SP
    S2 --> LG
    S3 --> CR
    S3 --> MK
    S3 --> SP
    S3 --> PL
    S4 --> CR
    S4 --> MK
    S5 --> SP
    S6 -.->|report only| FB[Feedback report]
    S7 -.->|browser only| LS[Local settings]