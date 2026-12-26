CODE = """
//@version=5
indicator("Weekly Demand & Supply [v24]", overlay=true, max_boxes_count=500, max_bars_back=5000)

i_side = input.string("Both", "1. Side", options=["Both", "Only Demand", "Only Supply"])
i_zFilt = input.string("All Unbroken", "2. Status", options=["All Unbroken", "Only Fresh (0 Touch)", "Max 1-Time Tested"])
i_maxD = input.int(10, "3. Demand Count", 0, 50)
i_maxS = input.int(10, "4. Supply Count", 0, 50)
i_lb = input.int(104, "5. Lookback (104W=2Y)", 26, 520)
i_maxBC = input.int(5, "Max Base", 1, 10)
i_maxBB = input.float(4.5, "Max Base Body %", 0.1)
i_w2wP = input.float(3.0, "Wick-to-Wick %", 0.1)
i_minLC = input.int(1, "Min LegOut", 1, 5)
i_maxLC = input.int(3, "Max LegOut", 1, 6)
i_minLP = input.float(5.0, "Min LegOut %", 0.1)
i_eachLP = input.float(4.0, "Each LegOut % (2+)", 0.1)
i_minLB = input.float(1.2, "LegOut/Base Ratio", 0.5)
i_prox = input.string("Body to Wick", "Proximal", options=["Body to Wick", "Wick to Wick", "Auto"])
i_exp = input.bool(true, "Expansional Distal")
i_maxT = input.int(2, "Max Touches", 0, 10)
i_tstP = input.float(8.0, "Away Move %", 0.1)
i_brkM = input.string("Wick", "Break Mode", options=["Wick", "Close"])
"""
