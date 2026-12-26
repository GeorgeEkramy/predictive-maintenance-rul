# Data

Nothing here is committed. Put each set under `data/raw/` as shown.

## Engines: `data/raw/cmapss/`
NASA C-MAPSS turbofan degradation simulation, from the
[NASA Prognostics Center of Excellence data repository](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/)
(A. Saxena, K. Goebel, D. Simon and N. Eklund, "Damage propagation modeling for aircraft engine
run-to-failure simulation", PHM08). The twelve `train_`, `test_` and `RUL_` files of FD001 to FD004.

SHA-256 of the files the published models were trained and measured on:

```text
963b5e22825b34d8b21c69e1aeb4af3e647050eb672ee8834ba4b5d91d2de0f8  train_FD001.txt
dac6c4dbc4e7c1bdeb5747da3d313d05c395bb99801b44a002b26a2ba13d788f  train_FD002.txt
2abbe9968cc5e8eb091980f51b20f62bb4127336d3482cb52071d53bf23329e2  train_FD003.txt
27ef6160b6a1dcb2613a88de9c239f763b223f02cdc41dc5cdedc5dc189b6218  train_FD004.txt
3cda7109ce17bafb5443f2ac926cfcf88154b941b8c4cf95eb55d1ddd6f52851  test_FD001.txt
de7b5bf7e998a985c378488480528b7c02cff1406a46740def362dda8d9b4e02  test_FD002.txt
299babd63c8d987cef079c4a425429f33b3a34797d803bbe2ad48c29dbd0d790  test_FD003.txt
1dc675fff0624bac10786927c6715b37d1297657137400d2b1a3138d777a3ba5  test_FD004.txt
a19c8ec94931949d0485bdc35118206e9c81c4547b422efb9cf86f4ceddbceca  RUL_FD001.txt
c851dd96a6ea6998d3c4a8f834d3c8013aa90e93a6ed950dc826ad0655b2906b  RUL_FD002.txt
df1e0566306b174a2de41c67a3e7a51877889598b78643fc3e5685259091b7cb  RUL_FD003.txt
196b836b85a95ac7fdbbf29c5fdf1657382eafa445644d114ffaaf50dc2975e1  RUL_FD004.txt
```

## Machine fleet: `data/raw/fleet/`
[Microsoft Azure Predictive Maintenance](https://www.kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance):
a **simulated** year of hourly telemetry, error codes, maintenance and failures for 100 machines. The five `PdM_*.csv`.

```text
9c2a2a010ad77227e2bb0c94e7971bca78810790ddd1f28a8bee4f12c2f62370  PdM_errors.csv
0c6c31a4fd52ef2df95ad7c44e8b0c8c32917bcef29ba5a1ba3ba45531ded3b7  PdM_failures.csv
5e8e1571c4999bf88abb7cae3925964c218d946fe851a9a100bb3d19330652bc  PdM_machines.csv
481ed4e155f609e6ca6130754d2c035453093902a507cce5b3f3e235995f1db6  PdM_maint.csv
d957f3c45bb83416b716600da8cffd72f4b6961db89867d9696ad19f7cb1bd4e  PdM_telemetry.csv
```

## Machine tool: `data/raw/ai4i/`
[AI4I 2020 Predictive Maintenance](https://doi.org/10.24432/C5HS5C), UCI Machine Learning Repository, CC BY 4.0.
10,000 **synthetic** readings of a milling process. `ai4i2020.csv`.

```text
dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e  ai4i2020.csv
```

## Hard disk: the quarterly Backblaze archives
[Backblaze Drive Stats](https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data): daily SMART
reports of the drives in Backblaze's data centres, with the day each one failed. Free to use with Backblaze named as
the source; the data itself may not be sold. Trained on Q4 2025 and Q1 2026, levels chosen on Q2, measured on Q3.

```text
57d0667cc03f23f16ded693e1e83e1ed28b7ea42d54b88d221734f5926030cb5  data_Q4_2025.zip
cad66574292b89bae8ec8370dbb5e90d2e0b45d61341502708df328fdb15ed5c  data_Q1_2026.zip
b30be47290580c1aee9a5155afadc97c26e36220722bc5ee689108e949c74acc  data_Q2_2026.zip
1f301a27292bd9b4d52e86ddee312ac42a37cd9480dc6621e725d9b4aaaa2088  data_Q3_2026.zip
```

## Bearing: `data/raw/cwru/`
[Case Western Reserve University Bearing Data Center](https://engineering.case.edu/bearingdatacenter): the healthy
baselines (97 to 100) and the drive-end faults of 0.007, 0.014 and 0.021 inch, each under four motor loads.

```text
16bf48babcf1c7ac224bc1a81cd9eafdb27e42d5cf559761907e067e8eeadf3c  97.mat
37e6612c05e65c415dcfa2ab27a3fda648a5863160fa898b884a14743044e045  98.mat
4b97e6b5361f45efb6951dc3b1aebcdb3b89cb69d0f96d6f5c297dd9f45eee75  99.mat
88a5990cb541320e91505a1d72139e1993500ffe6e292a451011667f4138ca78  100.mat
f80b0ea04fd06b372a0eaec7c056543ea37e4bb4727a5b173d2a5bacd2aa9cab  105.mat
e5cec7cdd138e6cd1deb9ed8634e5aaa9bc1bd7094ddc075bff606580eb6e883  106.mat
111ba8996a115684661a13c913bd74d8029a59294492f88aec7b03e175fdd388  107.mat
d415f0e65128bfa0b118c2051c988fb0dc6ce3e4c8aa45fdc5ad1d0967462e7d  108.mat
b00628f8dd8d1d930af77fa465d1e5cdb385fe259489053f91f3680bda7f640e  118.mat
bc72d9df7668219e004a0f711232b23ec0aed393eb9bd8f9f5483426f6b51330  119.mat
e0b7a584c49af52335ff0904a97d4afcf02d045625c582de63a7c85ce10b489c  120.mat
52f686e984ba8e9b04a047a57416271cdb322cee57ee105dce58926a24b966cb  121.mat
35a095307d0971477049b343a1b5981dde465a58fb7f233ad89b035068c1717d  130.mat
7883f7b83beadc54b2f301767f9145ce07055707182fb0278fdf0a6bb53ce3cb  131.mat
17a69ed5d2270b42532e678e35bbe2fa04a2cc413cf2bf9e88c7692de8662d18  132.mat
53f076cb0d905cf46bffaee7736abce8224ffed777deed03c0c863d762a90c71  133.mat
f5448673725c4ea2735fe7d3fe4b16ad82b217eac6b62c4bf351c4549b0a5229  169.mat
bcb73a5208b67265468232a2e342f53719850901671d0ee28494f3af97621f46  170.mat
63d0fdc1a68e64610ddfaf56a9c224d6137ab7b5c0d318eea1d542b9e5ffc029  171.mat
f75170ceef70d5da475671de0d2e52a0acd9b3883ad422b6deaf2907d888ba24  172.mat
5bea2c60f177215ba3ec4ae287faf745d7e14aed1a12efe9e37b27c27044bafc  185.mat
1b3b6f3ad38e891feaa8026fe957b34f62f9082785089cc74f6878acdfe88ec5  186.mat
0f1338cce89beb5c8d8e5e154579bc576354e7c7d1617ebd1759662c6f3100b2  187.mat
1981614324d653c2522bea68fd4fd87e337495b117d12596db67abd1e10e7443  188.mat
fa571b47cd942f9514a920b403fb7c053cd442bb2963a360a96d0f61432f03e9  197.mat
dbd58e4585ca8f8332c708b15936987ec0990ca701359fd2483dae2719df5b49  198.mat
ca4e6407fdb68845a6973da6028477911a62d018580063749fe956441be95cf2  199.mat
2526483d2701220a700df8e6c9db0c527641b0887225907f4096610dd7120f4b  200.mat
9f723d6d9d2eba714c6dc50f99321dffa73d8b1e4d3605675b2c2251511eff80  209.mat
596692397e77e129a00f7b7a61c4c3ffd6c7a59979b89039e7f70a7431cce1c7  210.mat
8296a02ee489c2d16cbd9fc278ca2e29b22475cec70ebe840558c78b6b743dc1  211.mat
bfe13761f545a26b217db897a12d27e16fec74306aa86ade8dbdc8ebe587c253  212.mat
fcc0ee740fa123b1f4683f555458891719efb2857afd9fdee63e8fde0ed14469  222.mat
7287410fd2217e3b332c5ab4732a68963be046d7d17bd40efa41cabe6a0514e5  223.mat
8a16894c2ff4d6bcdb9f4c345c0d5f13737b3bd6d15015d6b566c86e7a3ee7b7  224.mat
ece92fa141af03473fdfca80d00d9112472a20340224514e79979c6ddc97a6cf  225.mat
ebcbdb96612e8085bbdbf81f0e5e8e8a8d1a693d1ec559c4894f7792771aa9b2  234.mat
667e4bf1f213f92d10dca71d494ad002d8fd22bfd8004b31a4c71ccf0d764b66  235.mat
c411d6d9826cba8073430555dc833e05fcbe4c38535f3eb7f03c525ea6797589  236.mat
233d1edb2daa963658369119e389e30f02aca551dd7bb028ab33e7ba63edfd20  237.mat
```

## Any machine log: `data/raw/metropt/`
Six recorded failures of the compressed-air unit of metro trains in Porto, from
[MetroPT-3](https://doi.org/10.24432/C5VW3R) and [MetroPT2](https://doi.org/10.5281/zenodo.7766691) (CC BY 4.0),
cut into one file per failure in the layout of the [ICAD collection](https://huggingface.co/knoveleng/ICAD).
Nothing is trained on it: it only measures how well the detector notices a failure it was never shown.

```text
d79fa00cf20144dcfff62e4bd3042034e0b6aafd506ed5d2878e71fb19a07a31  001_MetroPT_id_1_air1-M3_tr_20000_1st_34328.csv
625395a635054093bae438fde9bfdc08196127a987d3e28bf81b4184fb4e291c  002_MetroPT_id_2_air2-M3_tr_20000_1st_35870.csv
7e13fe1008e8fc327f0dd8768cf34e7960884e1e4bdcd8d49b490826c227b405  003_MetroPT_id_3_air3-M3_tr_20000_1st_36692.csv
a584d33b77e5a10238e5feb2fc446bd073e71e89173a0322cab59ebfdfd5174a  004_MetroPT_id_4_air4-M3_tr_20000_1st_32124.csv
aff7b61ba0456ca39fd00b231553882e01cc9fe33d505fd4b693dae4a3254944  005_MetroPT_id_5_air5-M2_tr_20000_1st_35100.csv
4e46633cf48e63d932d23945695e986ef93b7e3981492e02210c7919a313c4b2  006_MetroPT_id_6_oil6-M2_tr_20000_1st_34899.csv
```
