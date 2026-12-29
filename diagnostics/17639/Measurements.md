# Recomputed measurements

Raw allocation heartbeats unless labeled. A dash marks a case outside a run. The stock binary and the matched base agree on the probe outputs. The timing tables show the median [minimum, maximum] of six measured processes after one warmup for each input and binary. See [Interpretation](Results.md) for definitions and limits.

## stable

Checked 451 process records including repeats, 22 distinct controls per main binary, 18 budget runs per main binary and 281 comparisons per probe variant.

| Case | lean | report | asym | early | eager | select | retry | focus |
|---|---|---|---|---|---|---|---|---|
| 1024 local reporter | 1084972 | 73 | 80 | 142 | 71 | 70 | 73 | 74 |
| 128 direct accessor | 109 | 109 | 109 | 113 | 41 | 41 | 109 | 19 |
| 128 mdata accessor | 136847 | 136848 | 52 | 113 | 41 | 41 | 44 | 45 |
| 128 mdata proj | 136843 | 136844 | 46 | 107 | 35 | 35 | 38 | 39 |
| 128 beta accessor | 136847 | 136848 | 52 | 113 | 41 | 41 | 44 | 45 |
| 128 two accessor | 136878 | 136879 | 136878 | 121 | 51 | 49 | 119 | 29 |
| 128 direct true | 33 | 33 | 33 | 35 | 35 | 35 | 33 | 14 |
| 128 oneLet true | 136767 | 136768 | 51 | 39 | 40 | 39 | 42 | 43 |
| 128 twoLet true | 136770 | 136771 | 136770 | 43 | 45 | 43 | 43 | 24 |
| 128 oneTag true | 136760 | 136761 | 46 | 35 | 35 | 35 | 38 | 39 |
| 128 mixed true | 136756 | 136757 | 136756 | 35 | 35 | 35 | 35 | 16 |
| 128 prodLet true | 136920 | 69 | 76 | 66 | 67 | 66 | 69 | 70 |
| 128 arg true | 47832 | 47832 | 47832 | 47834 | 31 | 31 | 47832 | 14 |
| 128 argTag true | 136782 | 136783 | 40 | 47834 | 31 | 31 | 34 | 35 |
| 128 argBoth true | 181204 | 181205 | 181204 | 47834 | 31 | 31 | 47834 | 16 |
| 128 keyArg true | 47834 | 47834 | 47834 | 47836 | 33 | 33 | 47834 | 13 |
| 128 abbrev true | 29 | 29 | 29 | 31 | 31 | 31 | 29 | 14 |
| 128 spin true | 20 | 20 | 20 | 22 | 3654 | 23 | 20 | 23 |
| 128 discardTag true | 26 | 27 | 31 | 47824 | 25 | 25 | 24 | 24 |
| 128 nested true | 270140 | 270141 | 270140 | 270146 | 88 | 270162 | 270144 | 270148 |
| 128 applied true | 67 | 67 | 67 | 67 | 67 | 67 | 67 | 67 |
| 128 dependent true | 136025 | 136026 | 60 | 48 | 48 | 48 | 51 | 52 |
| 128 wrong false | 136757 | 136758 | 44 | 57 | 37 | 136781 | 60 | 61 |
| 128 dependentWrong false | 2918 | 2919 | 1497 | 1953 | 1852 | 2994 | 1947 | 1951 |
| 128 otherField false | 180661 | 180662 | 47720 | 92023 | 92000 | 180685 | 92026 | 92027 |
| 128 inside direct accessor | 51 | 51 | 51 | 53 | 43 | 43 | 51 | 19 |
| 128 inside mdata accessor | 231257 | 231258 | 55 | 53 | 43 | 43 | 46 | 47 |
| 128 outside direct accessor | 96556 | 96556 | 96556 | 96558 | 37 | 37 | 96556 | 19 |
| 128 outside mdata accessor | 231245 | 231246 | 46 | 96558 | 37 | 37 | 40 | 41 |
| 128 literal direct accessor | 1869 | 1869 | 1869 | 1871 | 37 | 37 | 1869 | 19 |
| 128 literal mdata accessor | 5416 | 5417 | 46 | 1871 | 37 | 37 | 40 | 41 |
| 96 bare Body | 20 | 20 | — | — | — | 413 | 20 | 13 |
| 128 both Pattern | 145468 | 158 | — | — | — | 145473 | 157 | 159 |
| 128 tag Pattern | 145451 | 145452 | — | — | — | 145454 | 149 | 151 |

retry reduced counts in 169 cases, tied in 100 and increased counts in 12 with a maximum increase of 8.

focus reduced counts in 236 cases, tied in 11 and increased counts in 34 with a maximum increase of 12.

### First projection region at size 128 in Routes

| Case | Total HB | Entries | Path | Whole HB | Step args | Whole args | Whole app |
|---|---|---|---|---|---|---|---|
| direct | 33 | 1 | 1 | 0 | 0 | 0 | 0 |
| oneTag | 136760 | 1 | 2 | 136714 | 0 | 0 | 136052 |
| twoLet | 136770 | 1 | 2 | 136725 | 0 | 0 | 136052 |
| arg | 47832 | 1 | 1 | 0 | 47803 | 0 | 0 |
| argBoth | 181204 | 1 | 2 | 181173 | 0 | 47803 | 132677 |
| nested | 270140 | 2 | 2 | 270072 | 0 | 0 | 268673 |
| applied | 67 | 0 | 0 | 0 | 0 | 0 | 0 |

### End-to-end samples

| Input | Binary | Wall ms | User ms | System ms | Peak RSS MiB |
|---|---|---|---|---|---|
| KernelTime | base | 1426.12 [1402.95, 1556.01] | 1133.75 [1106.87, 1230.70] | 255.79 [233.41, 267.85] | 1471.9 [1471.8, 1472.2] |
| KernelTime | retry | 1003.84 [990.46, 1021.06] | 713.40 [684.38, 750.35] | 244.90 [220.69, 287.12] | 1472.2 [1471.7, 1472.4] |
| KernelTime | focus | 840.86 [829.25, 846.07] | 563.17 [540.95, 573.97] | 242.46 [226.44, 276.40] | 1471.8 [1471.4, 1472.1] |
| Smoke | base | 315.91 [302.08, 324.90] | 242.68 [220.09, 253.50] | 62.48 [54.59, 77.85] | 327.5 [327.3, 327.6] |
| Smoke | retry | 286.64 [277.38, 306.08] | 203.99 [187.01, 219.80] | 68.61 [61.62, 87.54] | 327.6 [327.2, 327.7] |
| Smoke | focus | 303.58 [289.81, 342.44] | 216.84 [204.54, 232.67] | 73.93 [63.92, 94.64] | 327.4 [326.9, 327.8] |
| Batch | base | 1287.08 [1273.44, 1301.66] | 1166.95 [1146.30, 1185.13] | 95.15 [67.77, 99.85] | 332.9 [332.7, 333.3] |
| Batch | retry | 440.44 [432.50, 462.97] | 348.97 [333.31, 363.19] | 74.94 [55.27, 94.11] | 331.2 [330.5, 331.4] |
| Batch | focus | 475.84 [455.31, 487.32] | 374.97 [360.98, 388.31] | 80.88 [62.19, 89.88] | 331.2 [330.4, 331.5] |
| Init/Prod | base | 195.58 [189.92, 198.53] | 163.94 [153.49, 175.30] | 25.43 [15.94, 34.54] | 145.0 [144.6, 145.1] |
| Init/Prod | retry | 197.61 [194.28, 200.78] | 165.92 [162.51, 173.90] | 23.55 [19.32, 24.94] | 145.1 [144.9, 145.7] |
| Init/Prod | focus | 212.61 [206.50, 232.71] | 171.90 [147.20, 181.35] | 38.63 [23.15, 51.72] | 145.2 [144.8, 145.3] |
| Init/List/Zip | base | 2577.63 [2555.87, 2631.28] | 2440.20 [2400.60, 2477.17] | 61.22 [47.21, 72.14] | 180.1 [179.3, 180.4] |
| Init/List/Zip | retry | 2568.82 [2536.31, 2679.15] | 2415.08 [2379.48, 2511.52] | 64.84 [47.40, 75.38] | 180.6 [179.4, 181.1] |
| Init/List/Zip | focus | 2687.48 [2621.47, 2801.80] | 2517.66 [2429.28, 2641.19] | 73.09 [55.69, 87.04] | 180.2 [179.7, 180.4] |

Across the 90 measured processes, guest CPU utilization was 9.5 [6.3, 10.5] percent. Major faults totaled 0. Involuntary context switches per process were 1468.0 [928.0, 7025.0].

### Timed comparisons in microseconds per call, including the loop

| Binary | Same | Direct | Spin | Local | Metadata | Argument |
|---|---|---|---|---|---|---|
| base | 0.463 [0.454, 0.492] | 6.185 [6.167, 6.420] | 4.250 [4.218, 4.479] | 12559.799 [12215.840, 12908.604] | 12619.521 [12432.817, 13848.029] | 4681.764 [4545.588, 4850.514] |
| retry | 0.478 [0.450, 0.527] | 6.635 [6.219, 17.226] | 4.524 [4.320, 5.143] | 7.267 [7.119, 8.499] | 6.901 [6.845, 8.686] | 4778.228 [4639.774, 4927.078] |
| focus | 0.463 [0.441, 0.491] | 3.680 [3.607, 4.462] | 4.726 [4.631, 4.960] | 7.413 [7.196, 9.836] | 7.218 [7.061, 8.345] | 3.567 [3.548, 3.595] |

### Separate counters around checked additions

| Input | Binary | Adds | Raw HB | Entries | Whole | Projected | Retries | Focus |
|---|---|---|---|---|---|---|---|---|
| Smoke | base | 52 | 336502 | 20 | 6 | 13 | 0 | 0 |
| Smoke | retry | 52 | 62903 | 18 | 4 | 13 | 2 | 0 |
| Smoke | focus | 52 | 62262 | 16 | 3 | 7 | 2 | 5 |
| Batch | base | 116 | 8334834 | 192 | 96 | 96 | 0 | 0 |
| Batch | retry | 116 | 25842 | 96 | 0 | 96 | 96 | 0 |
| Batch | focus | 116 | 25938 | 96 | 0 | 96 | 96 | 0 |
| Pattern | base | 11 | 10363 | 4 | 4 | 0 | 0 | 0 |
| Pattern | retry | 11 | 8583 | 1 | 0 | 1 | 1 | 0 |
| Pattern | focus | 11 | 8585 | 1 | 0 | 1 | 1 | 0 |
| Init/Prod | base | 23 | 31575 | 0 | 0 | 0 | 0 | 0 |
| Init/Prod | retry | 23 | 31575 | 0 | 0 | 0 | 0 | 0 |
| Init/Prod | focus | 23 | 31575 | 0 | 0 | 0 | 0 | 0 |
| Init/List/Zip | base | 170 | 881053 | 167 | 56 | 0 | 0 | 0 |
| Init/List/Zip | retry | 170 | 881429 | 167 | 56 | 0 | 0 | 0 |
| Init/List/Zip | focus | 170 | 881509 | 167 | 56 | 0 | 0 | 0 |

## night

Checked 459 process records including repeats, 27 distinct controls per main binary, 18 budget runs per main binary and 281 comparisons per probe variant.

| Case | lean | report | asym | early | eager | select | retry | focus |
|---|---|---|---|---|---|---|---|---|
| 1024 local reporter | 978438 | 73 | 80 | 142 | 71 | 70 | 73 | 74 |
| 128 direct accessor | 109 | 109 | 109 | 113 | 41 | 41 | 109 | 19 |
| 128 mdata accessor | 123487 | 123488 | 52 | 113 | 41 | 41 | 44 | 45 |
| 128 mdata proj | 123482 | 123483 | 45 | 106 | 34 | 34 | 37 | 38 |
| 128 beta accessor | 123487 | 123488 | 52 | 113 | 41 | 41 | 44 | 45 |
| 128 two accessor | 123516 | 123517 | 123516 | 121 | 51 | 49 | 119 | 29 |
| 128 direct true | 32 | 32 | 32 | 34 | 34 | 34 | 32 | 13 |
| 128 oneLet true | 123404 | 123405 | 50 | 38 | 39 | 38 | 41 | 42 |
| 128 twoLet true | 123408 | 123409 | 123408 | 42 | 44 | 42 | 42 | 23 |
| 128 oneTag true | 123397 | 123398 | 45 | 34 | 34 | 34 | 37 | 38 |
| 128 mixed true | 123394 | 123395 | 123394 | 34 | 34 | 34 | 34 | 15 |
| 128 prodLet true | 123567 | 59 | 66 | 56 | 57 | 56 | 59 | 60 |
| 128 arg true | 41922 | 41922 | 41922 | 41924 | 30 | 30 | 41922 | 13 |
| 128 argTag true | 123420 | 123421 | 39 | 41924 | 30 | 30 | 33 | 34 |
| 128 argBoth true | 161812 | 161813 | 161812 | 41924 | 30 | 30 | 41924 | 15 |
| 128 keyArg true | 41924 | 41924 | 41924 | 41926 | 32 | 32 | 41924 | 12 |
| 128 abbrev true | 28 | 28 | 28 | 30 | 30 | 30 | 28 | 13 |
| 128 spin true | 19 | 19 | 19 | 21 | 4384 | 22 | 19 | 22 |
| 128 discardTag true | 25 | 26 | 30 | 41914 | 24 | 24 | 23 | 23 |
| 128 nested true | 243265 | 243266 | 243265 | 243271 | 77 | 243287 | 243269 | 243273 |
| 128 applied true | 57 | 57 | 57 | 57 | 57 | 57 | 57 | 57 |
| 128 dependent true | 123434 | 123435 | 59 | 47 | 47 | 47 | 50 | 51 |
| 128 wrong false | 123395 | 123396 | 43 | 56 | 36 | 123419 | 59 | 60 |
| 128 dependentWrong false | 2830 | 2831 | 1483 | 1915 | 1817 | 2906 | 1908 | 1912 |
| 128 otherField false | 162290 | 162291 | 42067 | 80595 | 80572 | 162314 | 80598 | 80599 |
| 128 inside direct accessor | 53 | 53 | 53 | 55 | 43 | 43 | 53 | 19 |
| 128 inside mdata accessor | 159209 | 159210 | 55 | 55 | 43 | 43 | 46 | 47 |
| 128 outside direct accessor | 67868 | 67868 | 67868 | 67870 | 37 | 37 | 67868 | 19 |
| 128 outside mdata accessor | 159197 | 159198 | 46 | 67870 | 37 | 37 | 40 | 41 |
| 128 literal direct accessor | 2001 | 2001 | 2001 | 2003 | 37 | 37 | 2001 | 19 |
| 128 literal mdata accessor | 5816 | 5817 | 46 | 2003 | 37 | 37 | 40 | 41 |
| 96 bare Body | 19 | 19 | — | — | — | 412 | 19 | 12 |
| 128 both Pattern | 109358 | 158 | — | — | — | 109363 | 157 | 159 |
| 128 tag Pattern | 109341 | 109342 | — | — | — | 109344 | 149 | 151 |

retry reduced counts in 180 cases, tied in 89 and increased counts in 12 with a maximum increase of 8.

focus reduced counts in 238 cases, tied in 9 and increased counts in 34 with a maximum increase of 12.

### First projection region at size 128 in Routes

| Case | Total HB | Entries | Path | Whole HB | Step args | Whole args | Whole app |
|---|---|---|---|---|---|---|---|
| direct | 32 | 1 | 1 | 0 | 0 | 0 | 0 |
| oneTag | 123397 | 1 | 2 | 123352 | 0 | 0 | 122708 |
| twoLet | 123408 | 1 | 2 | 123364 | 0 | 0 | 122708 |
| arg | 41922 | 1 | 1 | 0 | 41894 | 0 | 0 |
| argBoth | 161812 | 1 | 2 | 161782 | 0 | 41894 | 119212 |
| nested | 243265 | 2 | 2 | 243208 | 0 | 0 | 241853 |
| applied | 57 | 0 | 0 | 0 | 0 | 0 | 0 |

### End-to-end samples

| Input | Binary | Wall ms | User ms | System ms | Peak RSS MiB |
|---|---|---|---|---|---|
| KernelTime | base | 1105.05 [1026.36, 1122.18] | 742.19 [708.39, 782.18] | 296.75 [246.06, 325.16] | 1303.6 [1300.2, 1305.9] |
| KernelTime | retry | 801.58 [765.98, 878.31] | 506.04 [471.89, 567.63] | 256.94 [242.49, 284.69] | 1302.6 [1301.5, 1305.4] |
| KernelTime | focus | 693.87 [659.31, 820.76] | 405.00 [359.72, 480.51] | 281.16 [243.81, 305.78] | 1303.2 [1302.1, 1305.9] |
| Smoke | base | 278.18 [272.59, 334.97] | 178.76 [167.38, 202.16] | 86.07 [67.39, 97.31] | 395.3 [394.6, 396.2] |
| Smoke | retry | 268.26 [263.69, 281.98] | 176.12 [161.69, 186.20] | 85.43 [76.08, 97.02] | 394.8 [394.7, 395.7] |
| Smoke | focus | 259.10 [252.74, 274.41] | 179.45 [145.77, 199.93] | 69.89 [50.96, 106.37] | 395.7 [395.2, 396.2] |
| Batch | base | 916.13 [873.34, 942.14] | 760.40 [747.61, 816.99] | 93.02 [71.11, 114.71] | 398.8 [397.8, 399.3] |
| Batch | retry | 407.47 [394.43, 410.77] | 296.12 [293.37, 322.74] | 84.88 [69.99, 103.08] | 398.1 [397.6, 399.1] |
| Batch | focus | 401.09 [397.30, 414.74] | 302.73 [287.52, 305.65] | 88.45 [78.27, 99.67] | 398.4 [397.7, 398.7] |
| Init/Prod | base | 167.19 [161.27, 181.13] | 135.24 [126.84, 154.59] | 23.52 [15.85, 30.16] | 144.2 [144.1, 144.4] |
| Init/Prod | retry | 171.62 [166.13, 185.32] | 143.10 [130.44, 151.01] | 25.31 [19.60, 30.69] | 144.6 [144.3, 145.4] |
| Init/Prod | focus | 167.92 [163.07, 174.39] | 139.00 [134.68, 142.95] | 23.54 [19.39, 26.91] | 144.4 [144.1, 144.7] |
| Init/List/Zip | base | 2133.33 [2029.41, 2337.21] | 1990.61 [1884.07, 2173.90] | 53.22 [39.03, 71.14] | 176.9 [176.6, 177.6] |
| Init/List/Zip | retry | 2161.17 [2067.76, 2252.62] | 1969.87 [1916.38, 2056.59] | 46.88 [35.59, 78.95] | 176.7 [176.5, 177.8] |
| Init/List/Zip | focus | 2122.54 [2020.11, 2245.84] | 1938.70 [1877.69, 2037.75] | 53.11 [43.03, 70.16] | 176.7 [176.4, 177.6] |

Across the 90 measured processes, guest CPU utilization was 7.8 [3.1, 13.3] percent. Major faults totaled 0. Involuntary context switches per process were 1448.5 [914.0, 6938.0].

### Timed comparisons in microseconds per call, including the loop

| Binary | Same | Direct | Spin | Local | Metadata | Argument |
|---|---|---|---|---|---|---|
| base | 0.357 [0.349, 0.372] | 4.747 [4.468, 5.098] | 3.550 [3.373, 3.717] | 7686.028 [7169.812, 8695.247] | 7635.133 [7143.903, 8102.200] | 2949.670 [2774.764, 4364.031] |
| retry | 0.374 [0.348, 0.463] | 4.558 [4.461, 5.090] | 3.477 [3.411, 3.679] | 5.253 [5.105, 6.315] | 5.007 [4.947, 5.022] | 2759.611 [2690.634, 3009.720] |
| focus | 0.352 [0.342, 0.395] | 2.789 [2.740, 3.045] | 3.644 [3.595, 4.068] | 5.358 [5.297, 7.638] | 5.306 [5.023, 6.360] | 2.780 [2.726, 4.057] |

### Separate counters around checked additions

| Input | Binary | Adds | Raw HB | Entries | Whole | Projected | Retries | Focus |
|---|---|---|---|---|---|---|---|---|
| Smoke | base | 52 | 299061 | 17 | 5 | 11 | 0 | 0 |
| Smoke | retry | 52 | 52186 | 15 | 3 | 11 | 2 | 0 |
| Smoke | focus | 52 | 51549 | 13 | 2 | 6 | 2 | 4 |
| Batch | base | 116 | 7517187 | 192 | 96 | 96 | 0 | 0 |
| Batch | retry | 116 | 16995 | 96 | 0 | 96 | 96 | 0 |
| Batch | focus | 116 | 17091 | 96 | 0 | 96 | 96 | 0 |
| Pattern | base | 11 | 8964 | 4 | 4 | 0 | 0 | 0 |
| Pattern | retry | 11 | 7041 | 1 | 0 | 1 | 1 | 0 |
| Pattern | focus | 11 | 7043 | 1 | 0 | 1 | 1 | 0 |
| Init/Prod | base | 23 | 24043 | 0 | 0 | 0 | 0 | 0 |
| Init/Prod | retry | 23 | 24043 | 0 | 0 | 0 | 0 | 0 |
| Init/Prod | focus | 23 | 24043 | 0 | 0 | 0 | 0 | 0 |
| Init/List/Zip | base | 176 | 699626 | 167 | 58 | 0 | 0 | 0 |
| Init/List/Zip | retry | 176 | 699743 | 167 | 56 | 0 | 2 | 0 |
| Init/List/Zip | focus | 176 | 699823 | 167 | 56 | 0 | 2 | 0 |

All checks passed.
