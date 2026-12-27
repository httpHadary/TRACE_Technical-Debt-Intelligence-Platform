# Java project ledger

D, V and E denote development, validation and evaluation. A dash means unavailable. Links go to maintainer diffs. Times are seconds from the initial runs. See [interpretation and limitations](REPORT.md).

## Registered pair ranks and hash persistence after consolidation

| Set | Commit | Files | Groups | Lexical | Coverage | AST | Info | Volume | Local | Marker | Lex@line | AST@line | Persists | Lex-sec | AST-sec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D | [elki-project/elki](https://github.com/elki-project/elki/commit/f280e9dc400510ce244a0cc65dbe597553568388) | 685 | 1576 | – | – | 178 | 366 | 505 | 782 | 33 | – | 1 | False | 3.560 | 2.207 |
| D | [apache/commons-text](https://github.com/apache/commons-text/commit/f646dccc4d7ea9f3f228f63487b5fb1079c99717) | 100 | 402 | – | – | 243 | 179 | 117 | 10 | 117 | – | 4 | False | 0.477 | 0.316 |
| D | [junit-team/junit4](https://github.com/junit-team/junit4/commit/7f2569fb5d16fdc35e632cf41dc10050655295b2) | 196 | 96 | 47 | 67 | 37 | 2 | 3 | 7 | 3 | 1 | 1 | True | 0.389 | 0.319 |
| D | [apache/commons-codec](https://github.com/apache/commons-codec/commit/d6d4b824539b0d4794200d05286fd3de1ff2f236) | 80 | 227 | 15 | 3 | 21 | 7 | 19 | 70 | 19 | 1 | 1 | True | 0.468 | 0.348 |
| V | [jhy/jsoup](https://github.com/jhy/jsoup/commit/07df0dea236d2fce4980dc3878bdb42920faf8b9) | 52 | 216 | 1 | 9 | 9 | 11 | 25 | 84 | 30 | 1 | 1 | True | 0.606 | 0.396 |
| V | [apache/commons-csv](https://github.com/apache/commons-csv/commit/63da95a9d9f897dea6addf46341ffb3d01f6c95b) | 11 | 37 | – | – | 2 | 2 | 2 | 15 | 2 | – | 1 | False | 0.099 | 0.092 |
| V | [google/gson](https://github.com/google/gson/commit/7dd33831246abf6e1d3ed568474b6571380d4762) | 122 | 211 | – | – | – | – | – | – | – | – | – | – | 0.882 | 0.513 |
| E | [square/javapoet](https://github.com/square/javapoet/commit/ed4da020b6bd7b741c6f0ac3d9498fffba5a99fb) | 30 | 40 | – | – | 3 | 4 | 4 | 14 | 4 | – | 1 | False | 0.096 | 0.058 |
| E | [h2database/h2database](https://github.com/h2database/h2database/commit/3f2e1e8223a443c17bad2d364887c1324da0924d) | 783 | 3739 | – | – | 3445 | 2391 | 2111 | 2480 | 2111 | – | 1 | False | 6.947 | 7.174 |
| E | [mybatis/mybatis-3](https://github.com/mybatis/mybatis-3/commit/cd4a0c2f5e45e5229c934440e0b5837ed3e009bd) | 384 | 388 | – | – | 11 | 19 | 41 | 7 | 41 | – | 1 | False | 0.733 | 0.527 |
| E | [javaparser/javaparser](https://github.com/javaparser/javaparser/commit/bff3eed67465e354905d7835acb8d7dddfc8f89d) | 788 | 2295 | – | – | 880 | 816 | 856 | 1079 | 870 | – | 1 | True | 4.003 | 2.642 |
| E | [checkstyle/checkstyle](https://github.com/checkstyle/checkstyle/commit/3aa99fde8e937ab19b8e0e31f6ce52f6ced58bf1) | 107 | 87 | 4 | 46 | 1 | 2 | 10 | 30 | 15 | 1 | 1 | False | 0.205 | 0.146 |
| E | [jgrapht/jgrapht](https://github.com/jgrapht/jgrapht/commit/6ec98809ada10db8a59d5c25c7e90179b4c5183e) | 360 | 851 | 91 | 292 | 174 | 43 | 40 | 190 | 40 | 1 | 1 | False | 0.926 | 0.693 |

## Raw migration pairs and pre-change compiler coverage

| Set | Commit | Pairs | Hits | Rebound | Stale | Controls | Files | Skipped | Calls | Unbound | Errors | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D | [apache/db-jdo](https://github.com/apache/db-jdo/commit/fd6d4ca454ed2c9d23726a8bd3033f59bbd52b1d) | 1 | 1 | 1 | 0 | 1 | 1066 | 0 | 44144 | 2071 | 5461 | 6.453 |
| D | [datafaker-net/datafaker](https://github.com/datafaker-net/datafaker/commit/e5b204b24488d818e87e9e800c69a32117917bfe) | 1 | 1 | 1 | 0 | 0 | 291 | 0 | 4973 | 5 | 6 | 1.963 |
| V | [moqui/bitronix](https://github.com/moqui/bitronix/commit/1937d8dd8f7a1db46dad44691c89dd707d06f893) | 2 | 2 | 2 | 0 | 0 | 155 | 0 | 5723 | 1239 | 1281 | 1.898 |
| E | [LINBIT/linstor-server](https://github.com/LINBIT/linstor-server/commit/d622c5ee5440e75931c4c55efb596098e5970c81) | 2 | 2 | 2 | 0 | 1 | 1549 | 357 | 61182 | 31391 | 72915 | 83.045 |
| E | [apache/parquet-java](https://github.com/apache/parquet-java/commit/831760d7081d7b93d89d242a76af248adc84ebd1) | 9 | 9 | 9 | 0 | 0 | 614 | 0 | 27880 | 4737 | 7250 | 7.239 |
| E | [NationalSecurityAgency/datawave](https://github.com/NationalSecurityAgency/datawave/commit/778473c648af8fc005f671f65360788dc7693184) | 8 | 7 | 7 | 0 | 0 | 8 | 0 | 1406 | 976 | 1669 | 1.952 |
| E | [quarkiverse/quarkus-freemarker](https://github.com/quarkiverse/quarkus-freemarker/commit/5ef9ad057187c2c96ffc21df0f3bd24e2fde67e2) | 1 | 1 | 1 | 0 | 0 | 17 | 0 | 261 | 84 | 297 | 1.162 |
| E | [Starlink/starjava](https://github.com/Starlink/starjava/commit/7e5704d4c2511c2dab0939bae88fab5f3c99e860) | 2 | 2 | 2 | 0 | 0 | 2 | 0 | 1261 | 398 | 589 | 1.467 |
| E | [Starlink/starjava](https://github.com/Starlink/starjava/commit/5c4906853f3270f353d968c55ba3142e985059ed) | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 49 | 18 | 51 | 0.605 |
| E | [Starlink/starjava](https://github.com/Starlink/starjava/commit/bec16d2d6c492d33a696bf8b96a48bc08fafd050) | 6 | 6 | 6 | 0 | 0 | 3 | 0 | 474 | 171 | 292 | 0.893 |
| E | [Starlink/starjava](https://github.com/Starlink/starjava/commit/0a1737f1014df674aec24bb99d1c565396e52ead) | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 135 | 11 | 11 | 0.755 |

## Raw wrapper pairs and pre-change compiler coverage

| Set | Commit | Pairs | Hits | Rebound | Stale | Controls | Files | Skipped | Calls | Unbound | Errors | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D | [apache/turbine-fulcrum-parser](https://github.com/apache/turbine-fulcrum-parser/commit/5d80f81da3ad4631fd392c30710533f70abe1fa6) | 3 | 3 | 3 | 0 | 0 | 1 | 0 | 1269 | 1168 | 305 | 0.939 |
| V | [jpcap/jpcap](https://github.com/jpcap/jpcap/commit/7169d1176ccfe688c4670782699520571af4c4ef) | 12 | 12 | 12 | 0 | 0 | 4 | 0 | 2885 | 0 | 1441 | 0.970 |
| D | [HotswapProjects/HotswapAgent](https://github.com/HotswapProjects/HotswapAgent/commit/56b668a911ee7946024a2163d0072f955cfc83a3) | 3 | 3 | 3 | 0 | 0 | 1 | 0 | 502 | 0 | 0 | 0.918 |
| E | [opencast/opencast](https://github.com/opencast/opencast/commit/d2e8c5e47372eeb219331f61d7120a4579e5d720) | 12 | 12 | 12 | 0 | 0 | 9 | 0 | 2135 | 1438 | 1391 | 2.089 |
| E | [glazedlists/glazedlists](https://github.com/glazedlists/glazedlists/commit/db2630efa572f4b45ae4757e1ad03b7f5886db3f) | 12 | 12 | 12 | 0 | 0 | 6 | 0 | 894 | 346 | 197 | 1.113 |
| E | [reisaraujo-miguel/jflap-ng](https://github.com/reisaraujo-miguel/jflap-ng/commit/c1ff33bc59e0c6928e93b2afe82c366be32a01fd) | 12 | 12 | 12 | 0 | 0 | 9 | 0 | 1591 | 710 | 761 | 1.223 |
| E | [intive-FDV/DynamicJasper](https://github.com/intive-FDV/DynamicJasper/commit/2f2ed2e1343e6f1534eb4fbbcb5640b9847977e2) | 3 | 0 | 0 | 0 | 0 | 2 | 0 | 167 | 125 | 99 | 0.744 |

## Activity and conditional co-edit retrieval at five. Last three columns describe joint count with directory tie-break

| Set | Project | Events | Freq | Recent | Multi | Recent | Directory | Joint | Joint-last | Joint-dir | P@5 | MRR | nDCG10 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D | elki-project/elki | 72 | 0.064 | 0.183 | 27 | 0.094 | 0.293 | 0.130 | 0.099 | 0.174 | 0.163 | 0.316 | 0.204 |
| D | apache/commons-text | 79 | 0.367 | 0.524 | 24 | 0.379 | 0.332 | 0.568 | 0.452 | 0.546 | 0.317 | 0.604 | 0.564 |
| D | junit-team/junit4 | 77 | 0.150 | 0.146 | 25 | 0.047 | 0.171 | 0.310 | 0.319 | 0.410 | 0.192 | 0.441 | 0.394 |
| D | apache/commons-codec | 80 | 0.199 | 0.399 | 15 | 0.317 | 0.456 | 0.524 | 0.360 | 0.592 | 0.360 | 0.632 | 0.617 |
| V | jhy/jsoup | 80 | 0.231 | 0.346 | 29 | 0.299 | 0.434 | 0.603 | 0.428 | 0.609 | 0.255 | 0.620 | 0.597 |
| V | apache/commons-csv | 80 | 0.815 | 0.782 | 20 | 0.879 | 0.879 | 0.725 | 0.696 | 0.725 | 0.210 | 0.482 | 0.586 |
| V | google/gson | 77 | 0.377 | 0.293 | 31 | 0.190 | 0.174 | 0.381 | 0.273 | 0.414 | 0.194 | 0.430 | 0.384 |
| E | square/javapoet | 39 | 0.891 | 0.898 | 4 | 0.625 | 0.625 | 0.625 | 0.625 | 0.625 | 0.450 | 0.812 | 0.577 |
| E | h2database/h2database | 80 | 0.114 | 0.071 | 64 | 0.080 | 0.084 | 0.201 | 0.143 | 0.194 | 0.269 | 0.575 | 0.356 |
| E | mybatis/mybatis-3 | 80 | 0.059 | 0.225 | 32 | 0.146 | 0.222 | 0.244 | 0.254 | 0.241 | 0.150 | 0.348 | 0.292 |
| E | javaparser/javaparser | 80 | 0.144 | 0.120 | 37 | 0.169 | 0.227 | 0.167 | 0.095 | 0.178 | 0.205 | 0.463 | 0.293 |
| E | checkstyle/checkstyle | 75 | 0.210 | 0.305 | 16 | 0.259 | 0.385 | 0.394 | 0.334 | 0.383 | 0.150 | 0.477 | 0.401 |
| E | jgrapht/jgrapht | 72 | 0.076 | 0.142 | 42 | 0.019 | 0.217 | 0.216 | 0.227 | 0.280 | 0.352 | 0.556 | 0.510 |

## Admissions F1 and primary four-marker performance

| Set | Project | N | Positive | Unmarked | Context | Rules | Words | Phrases | P | R | F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V | Dubbo | 1536 | 84 | 21 | 0.537 | 0.728 | 0.674 | 0.674 | 0.708 | 0.750 | 0.728 |
| V | Maven | 1047 | 136 | 41 | 0.157 | 0.725 | 0.680 | 0.679 | 0.758 | 0.691 | 0.723 |
| V | SpringFramework | 6836 | 96 | 25 | 0.273 | 0.660 | 0.399 | 0.496 | 0.673 | 0.708 | 0.690 |
| V | pooled | 9419 | 316 | 87 | 0.308 | 0.705 | 0.564 | 0.612 | 0.717 | 0.712 | 0.714 |
| E | Hive | 28089 | 1029 | 239 | 0.233 | 0.726 | 0.549 | 0.624 | 0.785 | 0.756 | 0.770 |
| E | Poi | 14164 | 605 | 75 | 0.403 | 0.835 | 0.628 | 0.695 | 0.855 | 0.851 | 0.853 |
| E | Storm | 3406 | 90 | 34 | 0.243 | 0.704 | 0.474 | 0.558 | 0.862 | 0.622 | 0.723 |
| E | Zookeeper | 2518 | 63 | 29 | 0.286 | 0.613 | 0.488 | 0.569 | 0.756 | 0.540 | 0.630 |
| E | pooled | 48177 | 1787 | 377 | 0.296 | 0.759 | 0.567 | 0.641 | 0.812 | 0.774 | 0.793 |

## Temporal edge calibration. Lower Brier is better

| Project | Edges | Kept | Errors | Trials | Joint | K-old | K-time | Pooled | Upstream | Unit | Temporal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| apache/commons-pool | 70 | 0 | 10 | – | – | – | – | – | – | – | – |
| apache/commons-collections | 785 | 785 | 0 | 2778 | 1454 | 0.0001 | 105.925 | 0.282 | 0.266 | 0.263 | 0.279 |
| apache/commons-dbutils | 26 | 25 | 0 | 218 | 99 | 0.0001 | 14.125 | 0.300 | 0.281 | 0.281 | 0.286 |
| apache/commons-configuration | 624 | 624 | 727 | 4671 | 2650 | 0.0001 | 0.750 | 0.311 | 0.280 | 0.278 | 0.278 |

## Future principal MAE in minutes by analysis step. Persistence, recent mean, drift and Chronos-2 small

| Project | Origins | P1 | M1 | D1 | C1 | P10 | M10 | D10 | C10 | P30 | M30 | D30 | C30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| org.apache:bcel | 10 | 48.300 | 185.700 | 55.400 | 88.200 | 173 | 288.400 | 251.200 | 212.100 | 1243.100 | 1184.600 | 1320.700 | 1238.500 |
| org.apache:beanutils | 9 | 173.900 | 513.300 | 179.600 | 289.600 | 420 | 753.900 | 381.400 | 550.100 | 1712.900 | 2035.600 | 1652.200 | 1967.600 |
| org.apache:cocoon | 74 | 40.700 | 152.800 | 116.500 | 108.400 | 653.000 | 645.300 | 1256.000 | 775.300 | 2028.400 | 2042.400 | 4021.100 | 2309.100 |
| org.apache:codec | 13 | 4.200 | 101.900 | 10.400 | 61.000 | 168.900 | 260.600 | 189.000 | 259.300 | 375 | 382.300 | 376.700 | 425.200 |
| org.apache:collections | 23 | 32 | 650.700 | 77.300 | 138.200 | 447.200 | 1017.800 | 587.700 | 693.800 | 1086.700 | 1649.600 | 1497.400 | 1726.000 |
| org.apache:commons-cli | 7 | 43.700 | 634.200 | 72.300 | 91.600 | 1830.300 | 1969.500 | 2206.500 | 1780.800 | 2788.900 | 3091.900 | 3652.800 | 2876.200 |
| org.apache:commons-exec | 5 | 0 | 7.000 | 5.200 | 10.700 | 54.600 | 61.000 | 88.600 | 55.200 | 188.200 | 192.400 | 236.600 | 163.800 |
| org.apache:commons-fileupload | 7 | 0.300 | 14.700 | 7.000 | 8.400 | 36.900 | 31.400 | 54.800 | 61.100 | 259.100 | 262.600 | 247.300 | 270.200 |
| org.apache:commons-io | 15 | 8.800 | 156.800 | 29.100 | 48.600 | 146.300 | 261.100 | 192.800 | 203.600 | 512.300 | 611.800 | 394.900 | 625.700 |
| org.apache:commons-jelly | 15 | 13.100 | 75.600 | 41.000 | 55.600 | 216.900 | 251.800 | 276.500 | 268.600 | 760.800 | 793.500 | 628.200 | 723.200 |
| org.apache:commons-jexl | 12 | 36.600 | 815.400 | 44.000 | 59.200 | 1531.100 | 882.800 | 1527.800 | 1544.100 | 1771 | 2330.000 | 1777.100 | 1720.600 |
| org.apache:configuration | 23 | 39.200 | 139.500 | 59.600 | 69.600 | 289.600 | 359.300 | 403.200 | 303.700 | 794.700 | 807.800 | 953.000 | 1056.300 |
| org.apache:daemon | 7 | 0 | 0.400 | 3.800 | 2.000 | 0 | 0.400 | 38.100 | 2.900 | 19.600 | 20 | 124.600 | 27.600 |
| org.apache:dbcp | 12 | 4.300 | 148.400 | 14.700 | 26.700 | 102.400 | 222.000 | 210.800 | 109.100 | 499.400 | 577.000 | 825.500 | 556.200 |
| org.apache:dbutils | 5 | 9.200 | 35.300 | 15.700 | 12.900 | 71.800 | 70.100 | 137.000 | 64.600 | 429 | 429.300 | 446.700 | 411.900 |
| org.apache:digester | 17 | 13.500 | 343.000 | 49.400 | 62.000 | 292.700 | 480.600 | 474.700 | 318.700 | 2770.200 | 2932.500 | 3227.000 | 2655.100 |
| org.apache:hive | 36 | 3232.300 | 3947.900 | 3365.900 | 3148.500 | 2599.000 | 3351.700 | 3246.200 | 3336.900 | 9802.100 | 10302.200 | 10689.300 | 9776.400 |
| org.apache:httpclient | 22 | 69.400 | 398.900 | 106.600 | 173.500 | 609 | 745.300 | 839.600 | 672.700 | 1121.000 | 1089.000 | 1919.300 | 1733.700 |
| org.apache:httpcore | 15 | 55.100 | 230.200 | 86.800 | 117.500 | 526.200 | 675.100 | 858.700 | 662.300 | 2071.800 | 2181.600 | 3065.100 | 2174.000 |
| org.apache:jxpath | 4 | 10 | 65.000 | 30.900 | 23.600 | 562 | 634.000 | 610.500 | 625.800 | 971.800 | 1023.400 | 1062.100 | 768.500 |
| org.apache:net | 17 | 273.600 | 375.700 | 278.400 | 309.900 | 377.800 | 486.800 | 421.300 | 473.400 | 612.900 | 701.200 | 644.500 | 802.500 |
| org.apache:ognl | 5 | 39.600 | 81.000 | 84.900 | 130.900 | 187.600 | 203.600 | 640.900 | 264.800 | 231.600 | 244.800 | 1591.400 | 487.500 |
| org.apache:validator | 11 | 3.900 | 85.600 | 19.900 | 14.400 | 148 | 213.900 | 205.100 | 134.000 | 310.300 | 364.200 | 491.100 | 265.800 |
| org.apache:vfs | 16 | 35.500 | 144.700 | 49.300 | 61.500 | 249.200 | 339.800 | 219.400 | 288.900 | 650.600 | 731.500 | 633.500 | 670.700 |
| pooled | 380 | 348.400 | 598.900 | 390.700 | 388.600 | 649.400 | 797.600 | 905.600 | 788.000 | 2057.900 | 2199.600 | 2714.800 | 2220.500 |

## Post-hoc MAE by observed change and sensitivity of the Chronos minus Persistence gap to dropping one project

| Step | Changed | P-changed | C-changed | C-unchanged | Macro-gap | Min-gap | Max-gap |
|---|---|---|---|---|---|---|---|
| 1 | 117 | 1131.410 | 1111.337 | 67.025 | 38.558 | 33.557 | 53.186 |
| 10 | 329 | 750.085 | 894.629 | 100.221 | 82.020 | 75.878 | 146.619 |
| 30 | 368 | 2124.981 | 2292.240 | 20.163 | 100.876 | 131.903 | 182.322 |

## Identical ordered peer results on queries of registered snapshots

| Project | Queries | Build-sec | Scan-ms | Indexed-ms |
|---|---|---|---|---|
| elki-project/elki | 200 | 1.491 | 128.980 | 3.048 |
| apache/commons-text | 200 | 0.259 | 30.217 | 9.737 |
| junit-team/junit4 | 200 | 0.184 | 6.321 | 0.488 |
| apache/commons-codec | 200 | 0.244 | 15.910 | 1.560 |
| jhy/jsoup | 200 | 0.243 | 19.505 | 6.486 |
| apache/commons-csv | 82 | 0.047 | 1.135 | 0.654 |
| google/gson | 200 | 0.309 | 16.617 | 1.377 |
| square/javapoet | 106 | 0.040 | 1.532 | 0.442 |
| h2database/h2database | 200 | 5.178 | 305.675 | 6.409 |
| mybatis/mybatis-3 | 200 | 0.611 | 28.400 | 1.380 |
| javaparser/javaparser | 200 | 2.237 | 210.260 | 11.436 |
| checkstyle/checkstyle | 200 | 0.131 | 6.090 | 0.648 |
| jgrapht/jgrapht | 200 | 0.667 | 67.613 | 1.921 |

## Exploratory MLCQ project folds. FN and TN follow by subtraction

| Task | Project | N | Positives | Base-TP | Base-FP | Receiver-TP | Receiver-FP |
|---|---|---|---|---|---|---|---|
| feature envy | alibaba/atlas | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | alibaba/cobar | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | alibaba/druid | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/aries-rsa | 1 | 1 | 0 | 0 | 0 | 0 |
| feature envy | apache/asterixdb | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/batik | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/beam | 2 | 0 | 0 | 1 | 0 | 1 |
| feature envy | apache/brooklyn-server | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/camel | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | apache/cloudstack | 3 | 0 | 0 | 2 | 0 | 1 |
| feature envy | apache/commons-math | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/commons-net | 1 | 1 | 0 | 0 | 0 | 0 |
| feature envy | apache/cxf | 2 | 1 | 1 | 1 | 1 | 0 |
| feature envy | apache/derby | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/directory-ldap-api | 3 | 0 | 0 | 1 | 0 | 1 |
| feature envy | apache/drill | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/eagle | 1 | 1 | 1 | 0 | 0 | 0 |
| feature envy | apache/felix | 3 | 1 | 0 | 1 | 0 | 1 |
| feature envy | apache/fop | 2 | 0 | 0 | 1 | 0 | 0 |
| feature envy | apache/geode | 2 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/giraph | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/hbase | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | apache/hive | 5 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/incubator-batchee | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/incubator-pinot | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/incubator-sentry | 2 | 1 | 0 | 0 | 0 | 1 |
| feature envy | apache/incubator-skywalking | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | apache/james-project | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/jmeter | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/jspwiki | 2 | 1 | 0 | 1 | 0 | 1 |
| feature envy | apache/kylin | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/lens | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/lucene-solr | 7 | 1 | 1 | 2 | 0 | 2 |
| feature envy | apache/nifi | 2 | 1 | 1 | 1 | 1 | 0 |
| feature envy | apache/ofbiz-framework | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/oodt | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/oozie | 1 | 1 | 1 | 0 | 1 | 0 |
| feature envy | apache/openjpa | 2 | 1 | 1 | 0 | 1 | 0 |
| feature envy | apache/pig | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/pivot | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/poi | 2 | 1 | 1 | 1 | 0 | 0 |
| feature envy | apache/qpid-jms | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/rocketmq | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/servicecomb-java-chassis | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | apache/servicemix-bundles | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/shindig | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/sis | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | apache/storm | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/struts | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/tomcat | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/tomee | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/xalan-j | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | apache/zookeeper | 1 | 1 | 0 | 0 | 1 | 0 |
| feature envy | eclipse/birt | 2 | 1 | 0 | 1 | 0 | 0 |
| feature envy | eclipse/ceylon | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/che | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/concierge | 1 | 1 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/gef-legacy | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | eclipse/ice | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/jetty.project | 1 | 1 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/kura | 2 | 0 | 0 | 0 | 0 | 1 |
| feature envy | eclipse/n4js | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | eclipse/org.aspectj | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | eclipse/paho.mqtt.java | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | eclipse/tycho | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/xtext-core | 2 | 0 | 0 | 1 | 0 | 0 |
| feature envy | eclipse/xtext-eclipse | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/xtext-extras | 2 | 0 | 0 | 0 | 0 | 1 |
| feature envy | eclipse/xtext-web | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | eclipse/xtext-xtend | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | epam/ngb | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | esri/maps-app-android | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | facebook/buck | 2 | 0 | 0 | 0 | 0 | 1 |
| feature envy | google/binnavi | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | google/error-prone-javac | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | google/exoplayer | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | google/guava | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | google/j2objc | 3 | 0 | 0 | 1 | 0 | 0 |
| feature envy | linkedin/cruise-control | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | microsoft/team-explorer-everywhere | 2 | 1 | 1 | 1 | 1 | 0 |
| feature envy | oracle/oci-java-sdk | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | oracle/soda-for-java | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | robolectric/robolectric | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | sap/sapmachine | 6 | 0 | 0 | 3 | 0 | 4 |
| feature envy | spring-projects/grails-ide | 1 | 0 | 0 | 0 | 0 | 1 |
| feature envy | spring-projects/spring-data-commons | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | spring-projects/spring-framework | 2 | 0 | 0 | 0 | 0 | 0 |
| feature envy | spring-projects/spring-loaded | 1 | 0 | 0 | 1 | 0 | 1 |
| feature envy | spring-projects/spring-security | 1 | 0 | 0 | 0 | 0 | 0 |
| feature envy | vmware/hillview | 1 | 0 | 0 | 1 | 0 | 0 |
| feature envy | vmware/xenon | 1 | 0 | 0 | 1 | 0 | 1 |
| long method | alibaba/atlas | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | alibaba/cobar | 2 | 1 | 1 | 0 | 0 | 0 |
| long method | alibaba/druid | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | alibaba/jvm-sandbox | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/accumulo | 2 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/activemq | 1 | 0 | 0 | 0 | 0 | 1 |
| long method | apache/activemq-artemis | 2 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/airavata | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/ambari | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/ant | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/apex-core | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/apex-malhar | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/aries | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/aries-jax-rs-whiteboard | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/aries-rsa | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/asterixdb | 3 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/batik | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/beam | 2 | 1 | 1 | 0 | 1 | 1 |
| long method | apache/brooklyn-server | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/camel | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | apache/cassandra | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/cayenne | 2 | 1 | 0 | 0 | 0 | 0 |
| long method | apache/cloudstack | 3 | 3 | 3 | 0 | 3 | 0 |
| long method | apache/commons-beanutils | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/commons-jcs | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/commons-net | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/cxf | 3 | 0 | 0 | 1 | 0 | 2 |
| long method | apache/derby | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/directory-ldap-api | 4 | 3 | 3 | 0 | 0 | 0 |
| long method | apache/directory-server | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/directory-studio | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/drill | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | apache/eagle | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/falcon | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/felix | 3 | 3 | 3 | 0 | 2 | 0 |
| long method | apache/flink | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/flume | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/fop | 4 | 4 | 3 | 0 | 3 | 0 |
| long method | apache/geode | 4 | 3 | 3 | 0 | 3 | 0 |
| long method | apache/giraph | 1 | 1 | 0 | 0 | 0 | 0 |
| long method | apache/groovy | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/hadoop | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/hadoop-common | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/hive | 7 | 6 | 5 | 0 | 6 | 0 |
| long method | apache/ignite | 3 | 2 | 2 | 0 | 1 | 0 |
| long method | apache/incubator-batchee | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/incubator-brooklyn | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/incubator-druid | 4 | 1 | 0 | 0 | 0 | 0 |
| long method | apache/incubator-gobblin | 1 | 0 | 0 | 1 | 0 | 1 |
| long method | apache/incubator-hudi | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/incubator-pinot | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/incubator-sentry | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/incubator-shardingsphere | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/incubator-skywalking | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/isis | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/jackrabbit-oak | 1 | 0 | 0 | 0 | 0 | 1 |
| long method | apache/james-project | 2 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/jmeter | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/jspwiki | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | apache/karaf-cellar | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/lucene-solr | 8 | 5 | 4 | 0 | 4 | 0 |
| long method | apache/manifoldcf | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/maven-javadoc-plugin | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/maven-plugins | 1 | 0 | 0 | 0 | 0 | 1 |
| long method | apache/nifi | 3 | 3 | 3 | 0 | 3 | 0 |
| long method | apache/nifi-registry | 1 | 0 | 0 | 0 | 0 | 1 |
| long method | apache/ofbiz | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/ofbiz-framework | 3 | 2 | 2 | 0 | 1 | 0 |
| long method | apache/olingo-odata4 | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/openjpa | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | apache/phoenix | 3 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/pig | 2 | 2 | 2 | 0 | 1 | 0 |
| long method | apache/pivot | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/poi | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/pulsar | 2 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/qpid-broker-j | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | apache/qpid-jms | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/rocketmq | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/rocketmq-externals | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/royale-compiler | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/shindig | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/sis | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/storm | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/struts | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/systemml | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/tinkerpop | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/tomcat | 2 | 1 | 1 | 0 | 0 | 0 |
| long method | apache/tomee | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/uima-uimaj | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/vxquery | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | apache/wicket | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/xalan-j | 2 | 1 | 0 | 0 | 0 | 0 |
| long method | apache/zeppelin | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | apache/zookeeper | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | aws/amazon-kinesis-video-streams-parser-library | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/birt | 5 | 3 | 3 | 0 | 2 | 0 |
| long method | eclipse/californium | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/ceylon | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/che | 5 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/eclipse.jdt.ls | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/elk | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/gef-legacy | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/hawkbit | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/ice | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/jetty.project | 1 | 1 | 0 | 0 | 1 | 0 |
| long method | eclipse/kapua | 1 | 0 | 0 | 0 | 0 | 1 |
| long method | eclipse/lsp4j | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/n4js | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | eclipse/openj9 | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/org.aspectj | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/orion.server | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/packagedrone | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/smarthome | 2 | 0 | 0 | 0 | 0 | 1 |
| long method | eclipse/tycho | 2 | 1 | 0 | 0 | 0 | 0 |
| long method | eclipse/xtext-core | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/xtext-eclipse | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/xtext-extras | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | eclipse/xtext-idea | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | eclipse/xtext-web | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | eclipse/xtext-xtend | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | epam/ngb | 1 | 1 | 1 | 0 | 0 | 0 |
| long method | esri/arcgis-runtime-samples-java | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | esri/maps-app-android | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | facebook/buck | 3 | 1 | 1 | 0 | 1 | 0 |
| long method | google/caja | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | google/closure-compiler | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | google/conscrypt | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | google/error-prone | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | google/error-prone-javac | 2 | 2 | 2 | 0 | 1 | 0 |
| long method | google/guava | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | google/j2objc | 3 | 2 | 2 | 0 | 2 | 1 |
| long method | google/nomulus | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | google/sagetv | 2 | 1 | 1 | 0 | 0 | 0 |
| long method | linkedin/cruise-control | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | microsoft/team-explorer-everywhere | 5 | 3 | 3 | 0 | 2 | 0 |
| long method | oracle/graal | 2 | 1 | 1 | 0 | 1 | 0 |
| long method | oracle/oci-java-sdk | 2 | 2 | 2 | 0 | 2 | 0 |
| long method | oracle/soda-for-java | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | oracle/weblogic-kubernetes-operator | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | sap/olingo-jpa-processor-v4 | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | sap/sapmachine | 13 | 9 | 9 | 0 | 7 | 1 |
| long method | spring-projects/spring-data-dev-tools | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | spring-projects/spring-data-jdbc-ext | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | spring-projects/spring-framework | 5 | 4 | 3 | 0 | 3 | 0 |
| long method | spring-projects/spring-ide | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | spring-projects/spring-integration | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | spring-projects/spring-loaded | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | spring-projects/spring-security | 1 | 1 | 0 | 0 | 0 | 0 |
| long method | tencent/qmui_android | 1 | 0 | 0 | 0 | 0 | 0 |
| long method | tencent/tinker | 1 | 1 | 1 | 0 | 1 | 0 |
| long method | vmware/hillview | 1 | 1 | 1 | 0 | 1 | 0 |
