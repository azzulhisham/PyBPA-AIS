import json
import gc
import glob
import logging

import duckdb
import pandas as pd
import geopandas as gpd

from sqlmodel import SQLModel, create_engine
from sqlalchemy import text
from urllib.parse import quote


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# install duckdb extensions
# wget http://extensions.duckdb.org/v1.2.0/linux_amd64_gcc4/spatial.duckdb_extension.gz
duckdb.sql("INSTALL spatial")

# loading spatial extension
# duckdb.sql("LOAD './app/spatial.duckdb_extension'")
duckdb.sql("LOAD spatial")


pswd = 'm4r1t1m3'
encoded_password = quote(pswd)
DATABASE_URL = f"postgresql://postgresadmin:{encoded_password}@marineai2.cxwk8yige5f2.ap-southeast-5.rds.amazonaws.com:5432/pnav"

pswd = 'm4r1t1m3'
encoded_password = quote(pswd)
SAVE_DATABASE_URL = f"postgresql://postgresadmin:{encoded_password}@marineai.cxwk8yige5f2.ap-southeast-5.rds.amazonaws.com:5432/bpa"


# -----------------------------
#    create postgres engine
# -----------------------------
def get_savedata_pgEngine():
    engine = create_engine(
        SAVE_DATABASE_URL, 
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,  # seconds    
        # echo=True
    )  # echo=True for logging SQL

    return engine



def get_pgEngine():
    engine = create_engine(
        DATABASE_URL, 
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,  # seconds    
        # echo=True
    )  # echo=True for logging SQL

    return engine


# ------------------------------
#      acquire lloyds data
# ------------------------------
def get_lloyds_data_v1():
    query = text("""
        SELECT imoshipno, 
            maritimemobileserviceidentitymmsinumber, 
            shipname, 
            exname, 
            callsign, 
            flagname, 
            shiptype, 
            yearofbuild, 
            grosstonnage, 
            nettonnage, 
            depth, 
            draught,
            mainenginedesigner, 
            mainenginerpm, 
            mainenginetype, 
            numberofallengines, 
            numberofauxiliaryengines, 
            primemoverdescriptivenarrative, 
            primemoverdescriptiveoverviewnarrative, 
            propulsiontype, 
            numberofpropulsionunits, 
            auxiliarygeneratorsdescriptivenarrative,
			ale.enginedesign AS engdesign,
            ale.numberofstroke,
            ale.mcr,
            ale.rpm,
            ale.maxspeed,
            ale.servicespeed,
            ale.speed,
            ale.consumption,
			AVG(aux.distillate) AS distillate,
			AVG(aux.residual) AS residual,
			AVG(aux.lng) AS lng
        FROM public.ais_lloyds al
        LEFT JOIN public.ais_lloyds_eng ale on al.maritimemobileserviceidentitymmsinumber = ale.mmsi
		LEFT JOIN public.ais_lloyds_aux aux on al.maritimemobileserviceidentitymmsinumber = aux.mmsi
		--WHERE lng IS NOT NULL
		GROUP BY imoshipno, 
            maritimemobileserviceidentitymmsinumber, 
            shipname, 
            exname, 
            callsign, 
            flagname, 
            shiptype, 
            yearofbuild, 
            grosstonnage, 
            nettonnage, 
            depth, 
            draught,
            mainenginedesigner, 
            mainenginerpm, 
            mainenginetype, 
            numberofallengines, 
            numberofauxiliaryengines, 
            primemoverdescriptivenarrative, 
            primemoverdescriptiveoverviewnarrative, 
            propulsiontype, 
            numberofpropulsionunits, 
            auxiliarygeneratorsdescriptivenarrative,
			ale.enginedesign,
            ale.numberofstroke,
            ale.mcr,
            ale.rpm,
            ale.maxspeed,
            ale.servicespeed,
            ale.speed,
            ale.consumption
		ORDER BY maritimemobileserviceidentitymmsinumber	
    """)

    # Define parameters
    params = {"mmsi": ''}

    df = pd.read_sql(query, con=get_pgEngine(), params=params)      
    # results = df.to_dict(orient='records')  

    # del df
    # gc.collect()        
    
    return df 


def get_lloyds_data():
    query = text("""
        WITH lloyds_aux AS (
            SELECT DISTINCT mmsi, 
                sum(mcr * numberofengines) OVER (PARTITION BY mmsi) AS auxloadfactor
	        FROM public.ais_lloyds_aux
	        ORDER BY mmsi            
        )
        SELECT imoshipno, 
            maritimemobileserviceidentitymmsinumber, 
            shipname, 
            exname, 
            callsign, 
            flagname, 
            shiptype, 
            yearofbuild, 
            grosstonnage, 
            nettonnage, 
            depth, 
            draught,
            mainenginedesigner, 
            mainenginerpm, 
            mainenginetype, 
            numberofallengines, 
            numberofauxiliaryengines, 
            primemoverdescriptivenarrative, 
            primemoverdescriptiveoverviewnarrative, 
            propulsiontype, 
            numberofpropulsionunits, 
            auxiliarygeneratorsdescriptivenarrative,
			ale.enginedesign AS engdesign,
            ale.numberofstroke,
            ale.mcr,
            ale.rpm,
            ale.maxspeed,
            ale.servicespeed,
            ale.speed,
            ale.consumption,
            aux.auxloadfactor
        FROM public.ais_lloyds al
        LEFT JOIN public.ais_lloyds_eng ale on al.maritimemobileserviceidentitymmsinumber = ale.mmsi
		LEFT JOIN lloyds_aux aux on al.maritimemobileserviceidentitymmsinumber = aux.mmsi
		ORDER BY maritimemobileserviceidentitymmsinumber		
    """)

    # Define parameters
    params = {"mmsi": ''}

    df = pd.read_sql(query, con=get_pgEngine(), params=params)      
    # results = df.to_dict(orient='records')  

    # del df
    # gc.collect()        
    
    return df 



# -------------------------------------------------------------
#    acquire emission calculation parameters from json file
# -------------------------------------------------------------
with open('ogv_emission_factors.json', 'r') as f:
    ogv_fac_str = f.read()


ogv_fac = json.loads(ogv_fac_str)
df_ogv_fac = pd.DataFrame.from_dict(ogv_fac)


with open('mgo_lng_emission_factors.json', 'r') as f:
    mgo_lng_fac_str = f.read()


mgo_lng_fac = json.loads(mgo_lng_fac_str)
df_mgo_lng_fac = pd.DataFrame.from_dict(mgo_lng_fac)


with open('aux_emission_factors.json', 'r') as f:
    aux_fac_str = f.read()


aux_fac = json.loads(aux_fac_str)
df_aux_fac = pd.DataFrame.from_dict(aux_fac)


with open('aux_mgo_lng_emission_factors.json', 'r') as f:
    aux_mgo_str = f.read()


aux_mgo_fac = json.loads(aux_mgo_str)
df_aux_mgo_fac = pd.DataFrame.from_dict(aux_mgo_fac)


with open('man_adj_factors_eng_slide.json', 'r') as f:
    la_fac_slide_str = f.read()


la_fac_slide = json.loads(la_fac_slide_str)
df_la_fac_slide = pd.DataFrame.from_dict(la_fac_slide)
df_la_fac_slide['minYear'] = 2004
df_la_fac_slide['maxYear'] = 9999
df_la_fac_slide['enginedesign'] = "MAN-B&W"    


with open('man_adj_factors_eng_conv.json', 'r') as f:
    la_fac_conv_str = f.read()


la_fac_conv = json.loads(la_fac_conv_str)
df_la_fac_conv = pd.DataFrame.from_dict(la_fac_conv)
df_la_fac_conv['minYear'] = 0
df_la_fac_conv['maxYear'] = 2004
df_la_fac_conv['enginedesign'] = "MAN-B&W"


df_la_man = duckdb.sql(f'''
    SELECT *,
    FROM df_la_fac_slide

    UNION ALL

    SELECT *,
    FROM df_la_fac_conv   
''').fetchdf()



logging.info('load auxiliary default load factor...')
with open('aux_default_lf.json', 'r') as f:
    aux_eng_defaultlf = f.read()

aux_eng_default_lf = json.loads(aux_eng_defaultlf)
df_aux_eng_default_lf = pd.DataFrame.from_dict(aux_eng_default_lf)


# -------------------------------------------------------------
#    acquire emission calculation parameters from json file
#                  (for Harbor Craft Only)
# -------------------------------------------------------------

with open('hc_ems_factor_pro.json', 'r') as f:
    hc_ems_factor_pro_str = f.read()


hc_ems_factor_pro = json.loads(hc_ems_factor_pro_str)
df_hc_ems_factor_pro = pd.DataFrame.from_dict(hc_ems_factor_pro)



with open('hc_ems_factor_aux.json', 'r') as f:
    hc_ems_factor_aux_str = f.read()


hc_ems_factor_aux = json.loads(hc_ems_factor_aux_str)
df_hc_ems_factor_aux = pd.DataFrame.from_dict(hc_ems_factor_aux)



with open('hc_ulsd_fcf.json', 'r') as f:
    hc_ulsd_fcf_str = f.read()


hc_ulsd_fcf = json.loads(hc_ulsd_fcf_str)
hc_ulsd_fcf_df = pd.DataFrame.from_dict(hc_ulsd_fcf)



# --------------------------------
#      port geometric setting
# --------------------------------
port_limit = [
    [3.2378532,113.0547983],
    [3.2374331,113.0692602],
    [3.2420712,113.0692602],
    [3.2415817,113.0738219],
    [3.2498370,113.0776332],
    [3.2499983,113.0669422],
    [3.2578343,113.0668776],
    [3.2568508,113.0771003],
    [3.2641063,113.0772779],
    [3.2640902,113.0675075],
    [3.2610751,113.0674267],
    [3.2611396,113.0664577],
    [3.2652349,113.0664093],
    [3.2654123,113.0645521],
    [3.2657347,113.0642775],
    [3.2664603,113.0643098],
    [3.2673632,113.0630179],
    [3.2673310,113.0592712],
    [3.2672020,113.0591258],
    [3.2671536,113.0587706],
    [3.2672503,113.0584314],
    [3.2675083,113.0578823],
    [3.2675244,113.0557344],
    [3.2690723,113.0557829],
    [3.2692078,113.0565085],
    [3.2708689,113.0587162],
    [3.2764274,113.0629543],
    [3.2799948,113.0630789],
    [3.3017203,113.0967899],
    [3.3084228,113.1052847],
    [3.3223749,113.0985765],
    [3.4010267,113.1577649],
    [3.4015046,113.1571403],
    [3.4018932,113.1566503],
    [3.4023354,113.1560664],
    [3.4027307,113.1555764],
    [3.4030389,113.1551736],
    [3.4033940,113.1547239],
    [3.4037023,113.1543212],
    [3.4039636,113.1539923],
    [3.4042048,113.1536836],
    [3.4045398,113.1532406],
    [3.4047944,113.1528647],
    [3.4051428,113.1523412],
    [3.4053572,113.1520190],
    [3.4055649,113.1517102],
    [3.4058396,113.1512941],
    [3.4061009,113.1509048],
    [3.4062818,113.1506363],
    [3.4064761,113.1503208],
    [3.4067709,113.1499047],
    [3.4070591,113.1494617],
    [3.4073070,113.1491059],
    [3.4074611,113.1488576],
    [3.4077358,113.1484482],
    [3.4081110,113.1478776],
    [3.4084192,113.1474145],
    [3.4087274,113.1469380],
    [3.4089351,113.1466292],
    [3.4091428,113.1463339],
    [3.4093170,113.1460721],
    [3.4096989,113.1454949],
    [3.4098932,113.1452062],
    [3.4100741,113.1449243],
    [3.4102483,113.1446290],
    [3.4105163,113.1441793],
    [3.4107241,113.1438236],
    [3.4109720,113.1434007],
    [3.4112735,113.1429107],
    [3.4115013,113.1425147],
    [3.4118497,113.1419240],
    [3.4121445,113.1414206],
    [3.4124326,113.1409374],
    [3.4126537,113.1405548],
    [3.4128480,113.1402326],
    [3.4140576,113.1382217],
    [3.4156206,113.1354927],
    [3.4172283,113.1324953],
    [3.4182108,113.1303031],
    [3.4193273,113.1279768],
    [3.4203097,113.1257846],
    [3.4212029,113.1238609],
    [3.4227021,113.1206701],
    [3.4240934,113.1171617],
    [3.4254366,113.1135572],
    [3.4263961,113.1108659],
    [3.4273076,113.1083187],
    [3.4283151,113.1049545],
    [3.4292266,113.1018787],
    [3.4298502,113.0993796],
    [3.4306658,113.0965441],
    [3.4314813,113.0934683],
    [3.4322489,113.0899599],
    [3.4328726,113.0870283],
    [3.4333523,113.0841928],
    [3.4336881,113.0819820],
    [3.4341199,113.0790023],
    [3.4345996,113.0756381],
    [3.4347915,113.0733313],
    [3.4352232,113.0689578],
    [3.4354151,113.0652092],
    [3.4356070,113.0613644],
    [3.4357030,113.0575677],
    [3.4356550,113.0532904],
    [3.4356070,113.0480999],
    [3.4353672,113.0431498],
    [3.4348874,113.0390167],
    [3.4346476,113.0369982],
    [3.4343597,113.0348835],
    [3.4340239,113.0322403],
    [3.4334962,113.0295489],
    [3.4331604,113.0267134],
    [3.4324888,113.0233492],
    [3.4319131,113.0208982],
    [3.4312894,113.0179665],
    [3.4309536,113.0163806],
    [3.4302490,113.0135123],
    [3.4293777,113.0103385],
    [3.4285461,113.0074423],
    [3.4275956,113.0046256],
    [3.4270016,113.0028006],
    [3.4263284,113.0009360],
    [3.4252987,112.9985159],
    [3.4243483,112.9958578],
    [3.4234770,112.9935568],
    [3.4225662,112.9911367],
    [3.4214573,112.9889547],
    [3.4205464,112.9868917],
    [3.4193188,112.9841939],
    [3.4182891,112.9819326],
    [3.4174575,112.9800282],
    [3.4160318,112.9776082],
    [3.4146061,112.9750691],
    [3.4132596,112.9728474],
    [3.4119923,112.9705861],
    [3.4106458,112.9682850],
    [3.4092597,112.9662220],
    [3.4074380,112.9634449],
    [3.4060915,112.9614612],
    [3.4038737,112.9580890],
    [3.4018143,112.9555103],
    [3.4003886,112.9536456],
    [3.3986065,112.9515033],
    [3.3971015,112.9495593],
    [3.3957550,112.9480121],
    [3.3944481,112.9465838],
    [3.3930620,112.9449969],
    [3.3915571,112.9433703],
    [3.3896561,112.9412280],
    [3.3877551,112.9393633],
    [3.3861710,112.9378161],
    [3.3846660,112.9364275],
    [3.3832799,112.9350787],
    [3.3807056,112.9327379],
    [3.3788442,112.9311113],
    [3.3767452,112.9293261],
    [3.3749630,112.9277391],
    [3.3723887,112.9257158],
    [3.3708838,112.9246050],
    [3.3692996,112.9233751],
    [3.3674382,112.9220659],
    [3.3654183,112.9207170],
    [3.3630421,112.9190507],
    [3.3604281,112.9172258],
    [3.3585667,112.9160752],
    [3.3555567,112.9142503],
    [3.3531012,112.9126237],
    [3.3508923,112.9113748],
    [3.3488530,112.9103355],
    [3.3474219,112.9095470],
    [3.3453827,112.9084360],
    [3.3432003,112.9074326],
    [3.3411967,112.9065366],
    [3.3395510,112.9057482],
    [3.3379052,112.9050314],
    [3.3365815,112.9044222],
    [3.3342559,112.9034187],
    [3.3321047,112.9024751],
    [3.3303556,112.9017242],
    [3.3287494,112.9011879],
    [3.3269646,112.9004370],
    [3.3254297,112.8999007],
    [3.3236093,112.8992929],
    [3.3212534,112.8985063],
    [3.3199683,112.8980414],
    [3.3175411,112.8972548],
    [3.3151852,112.8965755],
    [3.3134004,112.8961464],
    [3.3112586,112.8956101],
    [3.3085979,112.8948849],
    [3.3069617,112.8944098],
    [3.3052542,112.8940298],
    [3.3037602,112.8937447],
    [3.3025271,112.8934834],
    [3.3004876,112.8930558],
    [3.2982348,112.8926758],
    [3.2951756,112.8921294],
    [3.2931836,112.8918919],
    [3.2906224,112.8915356],
    [3.2881798,112.8911793],
    [3.2866620,112.8909893],
    [3.2841008,112.8907992],
    [3.2810653,112.8905617],
    [3.2793579,112.8904667],
    [3.2776030,112.8903479],
    [3.2747334,112.8902291],
    [3.2716505,112.8901104],
    [3.2686149,112.8900866],
    [3.2672395,112.8900866],
    [3.2656980,112.8900866],
    [3.2636739,112.8902071],
    [3.2613008,112.8903404],
    [3.2583954,112.8905403],
    [3.2563328,112.8906514],
    [3.2542480,112.8907625],
    [3.2529395,112.8908513],
    [3.2512983,112.8910291],
    [3.2498123,112.8911846],
    [3.2473061,112.8914734],
    [3.2449995,112.8917621],
    [3.2426708,112.8921398],
    [3.2403863,112.8925174],
    [3.2394992,112.8926285],
    [3.2379245,112.8929617],
    [3.2345311,112.8936504],
    [3.2316922,112.8942279],
    [3.2301618,112.8945167],
    [3.2284984,112.8950054],
    [3.2267019,112.8955164],
    [3.2243953,112.8961384],
    [3.2219112,112.8968048],
    [3.2183625,112.8977600],
    [3.2146585,112.8990262],
    [3.2112873,112.9001814],
    [3.2072728,112.9017586],
    [3.2051879,112.9025139],
    [3.2032361,112.9033358],
    [3.2006854,112.9044910],
    [3.1984896,112.9055351],
    [3.1958280,112.9068013],
    [3.1926120,112.9082896],
    [3.1920796,112.9085784],
    [3.1897729,112.9098002],
    [3.1871335,112.9112886],
    [3.1848711,112.9125104],
    [3.1828749,112.9136433],
    [3.1821430,112.9141098],
    [3.1800581,112.9154204],
    [3.1787716,112.9161757],
    [3.1757995,112.9182639],
    [3.1722495,112.9207004],
    [3.1703111,112.9220623],
    [3.1667526,112.9247280],
    [3.1638884,112.9269591],
    [3.1623551,112.9282051],
    [3.1589122,112.9311316],
    [3.1557587,112.9340001],
    [3.1519976,112.9374772],
    [3.1501171,112.9393316],
    [3.1479472,112.9415047],
    [3.1465874,112.9429825],
    [3.1443018,112.9454744],
    [3.1520266,112.9515012],
    [3.2378478,113.0547889],
    [3.2378532,113.0547983]       
]

portlimit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in port_limit]]
}


explosive_anchorage_area = [
    [3.3223739,113.0985745],
    [3.4010242,113.1577642],
    [3.4013287,113.1573648],
    [3.4016129,113.1570042],
    [3.4019285,113.1566011],
    [3.4025598,113.1557839],
    [3.4029454,113.1552946],
    [3.4035855,113.1544699],
    [3.4045364,113.1532411],
    [3.4047750,113.1528885],
    [3.4049766,113.1525873],
    [3.4052754,113.1521384],
    [3.4058280,113.1513079],
    [3.4062279,113.1507131],
    [3.4062583,113.1506696],
    [3.4063206,113.1505709],
    [3.4064313,113.1503894],
    [3.4064822,113.1503076],
    [3.4065692,113.1501869],
    [3.4067714,113.1498999],
    [3.4067874,113.1498744],
    [3.4068718,113.1497470],
    [3.4070311,113.1494976],
    [3.4072359,113.1492039],
    [3.4073082,113.1491033],
    [3.4074421,113.1488847],
    [3.4076121,113.1486299],
    [3.4077942,113.1483536],
    [3.4078638,113.1482477],
    [3.4080070,113.1480318],
    [3.4082132,113.1477193],
    [3.4084739,113.1473306],
    [3.4086371,113.1470767],
    [3.4087330,113.1469264],
    [3.4093507,113.1460177],
    [3.4097988,113.1453445],
    [3.4100041,113.1450328],
    [3.4101480,113.1448040],
    [3.4105222,113.1441542],
    [3.4110586,113.1432420],
    [3.4114390,113.1426109],
    [3.4119380,113.1417612],
    [3.4124931,113.1408115],
    [3.4128735,113.1401617],
    [3.4138153,113.1386059],
    [3.4145201,113.1374063],
    [3.4150752,113.1364316],
    [3.4154058,113.1358630],
    [3.4156864,113.1353569],
    [3.4159733,113.1348195],
    [3.4163725,113.1340760],
    [3.4167717,113.1333200],
    [3.4172582,113.1324203],
    [3.4177571,113.1312956],
    [3.4181126,113.1304896],
    [3.4187800,113.1291025],
    [3.4194723,113.1276342],
    [3.4200212,113.1264033],
    [3.4209255,113.1244477],
    [3.4218486,113.1224545],
    [3.4225409,113.1209925],
    [3.4227093,113.1206426],
    [3.4230648,113.1197303],
    [3.4235513,113.1184995],
    [3.4240128,113.1173373],
    [3.4244744,113.1161064],
    [3.4247800,113.1152754],
    [3.4252789,113.1139821],
    [3.4257654,113.1126137],
    [3.4265076,113.1105519],
    [3.4272810,113.1083400],
    [3.4278673,113.1064218],
    [3.4283600,113.1047411],
    [3.4285221,113.1042225],
    [3.4288589,113.1030916],
    [3.4291084,113.1022356],
    [3.4294639,113.1009048],
    [3.4298069,113.0994927],
    [3.4303308,113.0976557],
    [3.4310980,113.0948691],
    [3.4312352,113.0943755],
    [3.4314847,113.0934320],
    [3.4317591,113.0921824],
    [3.4320834,113.0906641],
    [3.4323766,113.0893145],
    [3.4328693,113.0869965],
    [3.4331375,113.0854532],
    [3.4334805,113.0833038],
    [3.4336738,113.0820604],
    [3.4338485,113.0808795],
    [3.4340605,113.0793862],
    [3.4342601,113.0779617],
    [3.4344160,113.0768745],
    [3.4345096,113.0761935],
    [3.4345969,113.0755811],
    [3.4346780,113.0747564],
    [3.4347466,113.0738567],
    [3.4347902,113.0733193],
    [3.4348526,113.0726945],
    [3.4349649,113.0715261],
    [3.4351270,113.0699016],
    [3.4352268,113.0689706],
    [3.4352705,113.0680834],
    [3.4353328,113.0670400],
    [3.4353765,113.0660153],
    [3.4354389,113.0647844],
    [3.4354701,113.0639971],
    [3.4355137,113.0631224],
    [3.4355636,113.0622164],
    [3.4355948,113.0614729],
    [3.4356197,113.0605357],
    [3.4356611,113.0592074],
    [3.4356695,113.0587449],
    [3.4356846,113.0581529],
    [3.4357014,113.0575877],
    [3.4356980,113.0571942],
    [3.4356913,113.0567350],
    [3.4356913,113.0563818],
    [3.4356879,113.0562607],
    [3.3223739,113.0985745]
]

explosive_anchorage_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in explosive_anchorage_area]]
}


petroleum_anchorage_area = [
    [3.4046930,112.9593370],
    [3.3543190,112.9967136],
    [3.3662865,113.0427618],
    [3.4325426,113.0236270],
    [3.4325042,113.0234047],
    [3.4324083,113.0230094],
    [3.4323589,113.0227981],
    [3.4323124,113.0225951],
    [3.4322688,113.0224071],
    [3.4322238,113.0222237],
    [3.4321488,113.0219064],
    [3.4320857,113.0216327],
    [3.4320272,113.0213861],
    [3.4319386,113.0210087],
    [3.4318786,113.0207275],
    [3.4318036,113.0203892],
    [3.4317435,113.0201080],
    [3.4316760,113.0197908],
    [3.4315979,113.0194164],
    [3.4314703,113.0188254],
    [3.4313458,113.0182480],
    [3.4311702,113.0174060],
    [3.4310981,113.0170677],
    [3.4310036,113.0166196],
    [3.4309525,113.0163730],
    [3.4308880,113.0161129],
    [3.4307829,113.0156903],
    [3.4306838,113.0152874],
    [3.4306223,113.0150378],
    [3.4305608,113.0147882],
    [3.4304407,113.0142919],
    [3.4302456,113.0135055],
    [3.4301285,113.0130770],
    [3.4300129,113.0126545],
    [3.4299105,113.0122798],
    [3.4298074,113.0119083],
    [3.4297096,113.0115543],
    [3.4295811,113.0110795],
    [3.4293522,113.0102494],
    [3.4290724,113.0092784],
    [3.4289527,113.0088599],
    [3.4288338,113.0084477],
    [3.4287150,113.0080311],
    [3.4285873,113.0075863],
    [3.4285413,113.0074241],
    [3.4284002,113.0070120],
    [3.4282799,113.0066534],
    [3.4281388,113.0062413],
    [3.4277690,113.0051433],
    [3.4276205,113.0046999],
    [3.4274690,113.0042372],
    [3.4273205,113.0037819],
    [3.4271912,113.0033831],
    [3.4270828,113.0030514],
    [3.4270101,113.0028252],
    [3.4268764,113.0024562],
    [3.4267041,113.0019771],
    [3.4265719,113.0016126],
    [3.4264724,113.0013359],
    [3.4263313,113.0009461],
    [3.4262199,113.0006827],
    [3.4260967,113.0003911],
    [3.4259749,113.0001040],
    [3.4258858,112.9998957],
    [3.4253927,112.9987351],
    [3.4252991,112.9985164],
    [3.4251491,112.9980969],
    [3.4249754,112.9976088],
    [3.4246554,112.9967224],
    [3.4244665,112.9961942],
    [3.4243551,112.9958787],
    [3.4242072,112.9954928],
    [3.4240431,112.9950599],
    [3.4237048,112.9941648],
    [3.4234734,112.9935544],
    [3.4228302,112.9918265],
    [3.4225619,112.9911114],
    [3.4216709,112.9893854],
    [3.4214347,112.9889122],
    [3.4204686,112.9867239],
    [3.4185847,112.9825837],
    [3.4174630,112.9800244],
    [3.4167116,112.9787662],
    [3.4159011,112.9773682],
    [3.4146666,112.9751745],
    [3.4140601,112.9741744],
    [3.4132711,112.9728678],
    [3.4125036,112.9714967],
    [3.4119722,112.9705504],
    [3.4113872,112.9695557],
    [3.4112584,112.9693298],
    [3.4106465,112.9682867],
    [3.4102445,112.9676848],
    [3.4096514,112.9668076],
    [3.4093360,112.9663351],
    [3.4089146,112.9656920],
    [3.4083563,112.9648448],
    [3.4079153,112.9641765],
    [3.4071450,112.9630133],
    [3.4068630,112.9626023],
    [3.4066174,112.9622304],
    [3.4063830,112.9618949],
    [3.4059503,112.9612490],
    [3.4054061,112.9604213],
    [3.4048060,112.9595126],
    [3.4046930,112.9593370]
]

petroleum_anchorage_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in petroleum_anchorage_area]]
}


gas_tanker_anchorage_area = [
    [3.3695746,112.9235899],
    [3.3226919,112.9749240],
    [3.3543213,112.9967132],
    [3.4046943,112.9593377],
    [3.4046033,112.9591969],
    [3.4044426,112.9589555],
    [3.4042865,112.9587175],
    [3.4041009,112.9584344],
    [3.4039862,112.9582610],
    [3.4038757,112.9580917],
    [3.4037610,112.9579455],
    [3.4035712,112.9577094],
    [3.4034377,112.9575444],
    [3.4032000,112.9572456],
    [3.4029768,112.9569656],
    [3.4028392,112.9567964],
    [3.4026556,112.9565666],
    [3.4024304,112.9562845],
    [3.4021926,112.9559858],
    [3.4018172,112.9555157],
    [3.4016691,112.9553235],
    [3.4015190,112.9551250],
    [3.4013208,112.9548638],
    [3.4011331,112.9546194],
    [3.4008954,112.9543102],
    [3.4006576,112.9539989],
    [3.4004783,112.9537649],
    [3.4003844,112.9536374],
    [3.4002134,112.9534348],
    [3.4000132,112.9531924],
    [3.3998609,112.9530127],
    [3.3996002,112.9526952],
    [3.3993291,112.9523713],
    [3.3991039,112.9521018],
    [3.3987618,112.9516923],
    [3.3985783,112.9514688],
    [3.3982905,112.9510948],
    [3.3980131,112.9507396],
    [3.3976002,112.9502027],
    [3.3972936,112.9498057],
    [3.3971080,112.9495675],
    [3.3969328,112.9493691],
    [3.3967722,112.9491831],
    [3.3965407,112.9489178],
    [3.3963446,112.9486921],
    [3.3961381,112.9484581],
    [3.3958357,112.9481092],
    [3.3956605,112.9479128],
    [3.3954124,112.9476371],
    [3.3951955,112.9474031],
    [3.3946761,112.9468327],
    [3.3944321,112.9465653],
    [3.3941881,112.9462895],
    [3.3938836,112.9459406],
    [3.3936438,112.9456648],
    [3.3934894,112.9454872],
    [3.3931557,112.9451090],
    [3.3929993,112.9449315],
    [3.3927282,112.9446390],
    [3.3924154,112.9443047],
    [3.3918662,112.9437167],
    [3.3912650,112.9430424],
    [3.3910137,112.9427547],
    [3.3905476,112.9422401],
    [3.3901104,112.9417424],
    [3.3898278,112.9414261],
    [3.3896534,112.9412271],
    [3.3895049,112.9410772],
    [3.3892318,112.9408143],
    [3.3890055,112.9405917],
    [3.3888369,112.9404241],
    [3.3886735,112.9402645],
    [3.3885075,112.9401036],
    [3.3880575,112.9396599],
    [3.3877251,112.9393282],
    [3.3874927,112.9391063],
    [3.3872468,112.9388707],
    [3.3869765,112.9386054],
    [3.3860361,112.9376931],
    [3.3857470,112.9374278],
    [3.3854524,112.9371571],
    [3.3852443,112.9369649],
    [3.3850335,112.9367700],
    [3.3848308,112.9365778],
    [3.3846471,112.9364154],
    [3.3844390,112.9362069],
    [3.3839688,112.9357548],
    [3.3835986,112.9353921],
    [3.3831013,112.9349183],
    [3.3824879,112.9343607],
    [3.3821798,112.9340819],
    [3.3817744,112.9337110],
    [3.3813096,112.9332914],
    [3.3809610,112.9329746],
    [3.3803097,112.9323926],
    [3.3797449,112.9319026],
    [3.3795071,112.9316915],
    [3.3789775,112.9312286],
    [3.3785424,112.9308577],
    [3.3771452,112.9296666],
    [3.3766074,112.9292063],
    [3.3753049,112.9280396],
    [3.3749806,112.9277553],
    [3.3743509,112.9272626],
    [3.3740293,112.9270082],
    [3.3734753,112.9265696],
    [3.3725038,112.9258074],
    [3.3724021,112.9257283],
    [3.3722147,112.9255861],
    [3.3720165,112.9254426],
    [3.3718599,112.9253273],
    [3.3717033,112.9252093],
    [3.3715359,112.9250859],
    [3.3713860,112.9249759],
    [3.3712414,112.9248713],
    [3.3709161,112.9246299],
    [3.3707982,112.9245387],
    [3.3706028,112.9243858],
    [3.3704073,112.9242356],
    [3.3701382,112.9240277],
    [3.3699013,112.9238440],
    [3.3697446,112.9237206],
    [3.3696362,112.9236388],
    [3.3695960,112.9236053],
    [3.3695746,112.9235899]
]

gas_tanker_anchorage_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in gas_tanker_anchorage_area]]
}


waiting_anchorage_area = [
    [3.2840961,112.8907999],
    [3.2992947,112.9566564],
    [3.3395039,112.9057268],
    [3.3393837,112.9056752],
    [3.3391532,112.9055734],
    [3.3390143,112.9055132],
    [3.3388282,112.9054328],
    [3.3386578,112.9053583],
    [3.3384560,112.9052708],
    [3.3382198,112.9051675],
    [3.3380151,112.9050786],
    [3.3377989,112.9049811],
    [3.3375541,112.9048678],
    [3.3373279,112.9047646],
    [3.3369242,112.9045782],
    [3.3365534,112.9044089],
    [3.3361754,112.9042455],
    [3.3357174,112.9040500],
    [3.3355019,112.9039561],
    [3.3352288,112.9038381],
    [3.3348967,112.9036946],
    [3.3347414,112.9036275],
    [3.3336371,112.9031389],
    [3.3327548,112.9027505],
    [3.3317253,112.9022818],
    [3.3310836,112.9020274],
    [3.3303382,112.9017343],
    [3.3298784,112.9015698],
    [3.3293036,112.9013806],
    [3.3288028,112.9012161],
    [3.3280000,112.9008752],
    [3.3272282,112.9005497],
    [3.3268423,112.9003971],
    [3.3263346,112.9002140],
    [3.3249839,112.8997562],
    [3.3241004,112.8994511],
    [3.3232372,112.8991662],
    [3.3220490,112.8987695],
    [3.3207085,112.8983117],
    [3.3192563,112.8978031],
    [3.3174791,112.8972436],
    [3.3160472,112.8968266],
    [3.3147270,112.8964705],
    [3.3131935,112.8960941],
    [3.3119748,112.8957890],
    [3.3108476,112.8954940],
    [3.3095375,112.8951379],
    [3.3084306,112.8948429],
    [3.3072728,112.8945072],
    [3.3069387,112.8944062],
    [3.3066552,112.8943411],
    [3.3062404,112.8942534],
    [3.3054478,112.8940733],
    [3.3046460,112.8939164],
    [3.3038626,112.8937641],
    [3.3032313,112.8936348],
    [3.3023880,112.8934502],
    [3.3017659,112.8933256],
    [3.3011161,112.8931917],
    [3.3005724,112.8930763],
    [3.3004940,112.8930579],
    [3.3000010,112.8929748],
    [3.2990194,112.8928086],
    [3.2981392,112.8926609],
    [3.2973697,112.8925224],
    [3.2969457,112.8924486],
    [3.2963098,112.8923332],
    [3.2956785,112.8922224],
    [3.2951946,112.8921347],
    [3.2945633,112.8920562],
    [3.2939319,112.8919824],
    [3.2934338,112.8919153],
    [3.2925208,112.8917960],
    [3.2917418,112.8916867],
    [3.2910670,112.8915972],
    [3.2902681,112.8914829],
    [3.2893204,112.8913388],
    [3.2883876,112.8912046],
    [3.2874498,112.8910853],
    [3.2866261,112.8909809],
    [3.2858818,112.8909312],
    [3.2853162,112.8908865],
    [3.2844974,112.8908219],
    [3.2840961,112.8907999]
]

waiting_anchorage_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in waiting_anchorage_area]]
}


general_cargo_anchorage_area = [
    [3.2378687,113.0547237],
    [3.1520858,112.9515553],
    [3.1442870,112.9455471],
    [3.1466009,112.9430580],
    [3.1478864,112.9413414],
    [3.1502861,112.9392815],
    [3.1520001,112.9372215],
    [3.1557709,112.9337025],
    [3.1591132,112.9311275],
    [3.1625412,112.9282093],
    [3.1639981,112.9270077],
    [3.1669119,112.9246044],
    [3.1702542,112.9218578],
    [3.1723110,112.9206562],
    [3.1759103,112.9182529],
    [3.1789955,112.9161072],
    [3.1801096,112.9153347],
    [3.1821663,112.9138756],
    [3.1831090,112.9136181],
    [3.1848230,112.9125881],
    [3.1873082,112.9111290],
    [3.1895364,112.9099274],
    [3.1917645,112.9087257],
    [3.1957066,112.9068375],
    [3.1985346,112.9054642],
    [3.2009341,112.9043484],
    [3.2032479,112.9033184],
    [3.2053903,112.9023743],
    [3.2071043,112.9016018],
    [3.2115604,112.9001427],
    [3.2145598,112.8990269],
    [3.2185018,112.8976536],
    [3.2223581,112.8966236],
    [3.2244148,112.8959370],
    [3.2267285,112.8955936],
    [3.2287852,112.8950787],
    [3.2316988,112.8943920],
    [3.2366690,112.8931904],
    [3.2403539,112.8924179],
    [3.2450670,112.8916454],
    [3.2477235,112.8913021],
    [3.2497801,112.8911304],
    [3.2538933,112.9853725],
    [3.2378687,113.0547237]
]

general_cargo_anchorage_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in general_cargo_anchorage_area]]
}


berth_area = [
    [3.2578343,113.0668776],
    [3.2568508,113.0771003],
    [3.2641063,113.0772779],
    [3.2640902,113.0675075],
    [3.2610751,113.0674267],
    [3.2578343,113.0668776]
]

berth_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in berth_area]]
}


berth_area_b = [
    [3.2420712,113.0692602],
    [3.2415817,113.0738219],
    [3.2498370,113.0776332],
    [3.2499983,113.0669422],
    [3.2420712,113.0692602]
]

berth_b_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in berth_area_b]]
}


berth_area_c = [
    [3.2640902,113.0675075],
    [3.2652349,113.0664093],
    [3.2654123,113.0645521],
    [3.2657347,113.0642775],
    [3.2664603,113.0643098],
    [3.2673632,113.0630179],
    [3.2673310,113.0592712],
    [3.2672020,113.0591258],
    [3.2671536,113.0587706],
    [3.2672503,113.0584314],
    [3.2675083,113.0578823],
    [3.2675244,113.0557344],   
    [3.2640902,113.0557344],
    [3.2640902,113.0675075] 
]

berth_c_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in berth_area_c]]
}


exclusion_area = [
    [3.1445441,112.9453754],
    [3.1263752,112.9524136],
    [3.1474579,113.0912876],
    [3.2385543,113.0692291],
    [3.2380401,113.0546379],
    [3.1520001,112.9513407],
    [3.1445441,112.9453754]
]

exclusion_limit = {
    "type": "Polygon",
    "coordinates": [[[lng, lat] for lat, lng in exclusion_area]]
}



# -------------------------
#     load lloyds data
# -------------------------
logging.info('load lloyds data...')
df_lloyds_db = get_lloyds_data()


logging.info('merge lloyds data with constant auxiliary power value...')
df_lloyds = duckdb.sql(f'''
    SELECT *
    FROM df_lloyds_db ll
    LEFT JOIN df_aux_eng_default_lf axep ON ll.shiptype LIKE '%' || axep."Vessel Type" || '%'
''').fetchdf()



# -------------------------------------------------
#         calculation process start here
# -------------------------------------------------
savedata_pgEngine = get_savedata_pgEngine()
folder_path = '/Users/zultan/Downloads/datastorage'
files = glob.glob(f"{folder_path}/*")


for n in files:
    # Importing Parquet File - Obtain AIS data and specify its anchorage zone

    logging.info(f'read parquet file...{n}')
    # parq_file = f'/Users/zultan/Downloads/datastorage/pyais_gold20230101.parquet'
    parq_file = n

    df_ais = duckdb.sql(f'''
        SELECT mmsi, 
            navStatus,
            navStatusDesc,
            sog, 
            cog, 
            rot, 
            trueHeading, 
            ts, 
            next_ts,
            longitude, 
            latitude,
            COALESCE(LEAD(longitude) OVER (PARTITION BY mmsi ORDER BY ts), longitude) AS next_long,
            COALESCE(LEAD(latitude) OVER (PARTITION BY mmsi ORDER BY ts), latitude) AS next_lat,
            CASE
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({explosive_anchorage_limit})) THEN 1
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({petroleum_anchorage_limit})) THEN 2
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({gas_tanker_anchorage_limit})) THEN 3
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({waiting_anchorage_limit})) THEN 4
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({general_cargo_anchorage_limit})) THEN 5
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({berth_limit})) THEN 10
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({berth_b_limit})) THEN 11
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({berth_c_limit})) THEN 12            
                WHEN ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({exclusion_limit})) THEN -1
            ELSE
                0
            END AS zonelimit
        FROM "{parq_file}" 
        WHERE latitude <= 90 AND latitude >= -90 AND
        ST_Within(ST_Point(longitude, latitude), ST_GeomFromGeoJSON({portlimit}))
        ORDER BY mmsi,ts
    ''').fetchdf()


    # vessel in moving
    logging.info('merge AIS data with Lloyds data...')
    df_ais_lloyds = duckdb.sql(f'''
        SELECT ais.*,
        lloyds.*,
        CASE
            WHEN lloyds.maxspeed is null OR lloyds.maxspeed = 0 THEN lloyds.servicespeed
            ELSE lloyds.maxspeed
        END AS enginespeed,
        DATEDIFF('second', ts, next_ts) AS opttime,
        ST_Distance_Spheroid(ST_Point(ais.latitude, ais.longitude), ST_Point(ais.next_lat, ais.next_long)) / 1852 AS distance_nm
        FROM df_ais ais
        LEFT JOIN df_lloyds lloyds ON lloyds.maritimemobileserviceidentitymmsinumber = ais.mmsi
        WHERE lloyds.shiptype NOT IN ('Pilot Vessel', 'Tug')
        --WHERE ais.sog > 0 AND lloyds.mcr IS NOT NULL 
            --AND (lloyds.maxspeed is null OR lloyds.maxspeed = 0) 
            --AND (lloyds.servicespeed is null OR lloyds.servicespeed = 0)
        ORDER BY mmsi, ts
    ''').fetchdf()


    logging.info('calculate load factor...')
    emissions = duckdb.sql(f'''
        SELECT *,
            POWER(sog/enginespeed, 3) * 100 AS loadfactor,
            (mcr * POWER(sog/enginespeed, 3) * (opttime / 3600)) as emissions,
            CASE
                WHEN zonelimit in (0, 1, 2, 3, 4, 5) AND sog >= 1 AND ((cog >= 320 AND cog <= 360) OR (cog >= 0 AND cog < 170)) THEN Transit * auxloadfactor * (opttime / 3600)
                WHEN zonelimit in (0, 1, 2, 3, 4, 5) AND sog >= 1 AND (cog >= 170 AND cog < 320) THEN Transit  * auxloadfactor * (opttime / 3600)
                WHEN zonelimit in (0, 1, 2, 3, 4, 5) AND sog < 1 AND ((cog >= 320 AND cog <= 360) OR (cog >= 0 AND cog < 170)) THEN Hoteling * auxloadfactor * (opttime / 3600)
                WHEN zonelimit in (0, 1, 2, 3, 4, 5) AND sog < 1 AND (cog >= 170 AND cog < 320) THEN Hoteling * auxloadfactor * (opttime / 3600)
                WHEN zonelimit in (10, 11, 12) AND sog < 1 THEN Hoteling * auxloadfactor * (opttime / 3600)
                WHEN zonelimit in (10, 11, 12) AND sog >= 1 THEN Maneuvering * auxloadfactor * (opttime / 3600)         
            END AS aux_emissions            
            --(mcr * POWER(sog/enginespeed, 3) * (distance_nm/sog)) as emissions1
        FROM df_ais_lloyds
        ORDER BY mmsi
    ''').fetchdf()


    logging.info('calculate emission for oil engine...')
    oil_emissions = duckdb.sql(f'''
        WITH ogv AS (
            SELECT *
            FROM df_mgo_lng_fac
        )
        SELECT ems.*,
            ogv.EngineCategory, ogv.Tier,
            ogv.CH4 * ems.emissions AS CH4, 
            ogv.CO * ems.emissions AS CO, 
            ogv.CO2 * ems.emissions AS CO2, 
            ogv.DPM * ems.emissions AS DPM, 
            ogv.HC * ems.emissions AS HC, 
            ogv.N2O * ems.emissions AS N2O, 
            ogv.NOx * ems.emissions AS NOx, 
            ogv.PM10 * ems.emissions AS PM10, 
            ogv."PM2.5" * ems.emissions AS "PM2.5", 
            ogv.SOx * ems.emissions AS SOx,
            ogv.hfo_bsfc,
            ogv.mgo_bsfc,
            'eng' AS emission_scr,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 'Hotelling In Anchor'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 'Transit In'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 'Manoeuvring Out'
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 'Berth Manoeuvring'
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 'Hotelling At Berth'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa    -- emission factor adjustment for CO             	
        FROM emissions ems
        LEFT JOIN ogv ON ogv.EngineType = ems.mainenginetype 
            AND (ogv.MinYearRange <= ems.yearofbuild
            AND ogv.MaxYearRange > ems.yearofbuild)
            AND (ogv.MinRPM <= ems.mainenginerpm
            AND ogv.MaxRPM > ems.mainenginerpm) 
        WHERE primemoverdescriptivenarrative != 'Non Propelled'
            AND ems.mainenginetype IS NOT NULL
            AND ems.mainenginerpm IS NOT NULL
            AND ems.yearofbuild IS NOT NULL 
            AND  ems.zonelimit >= 0   
        ORDER BY mmsi, ts      
    ''').fetchdf()


    ogv_emissions = duckdb.sql(f'''
        WITH ogv AS (
            SELECT *
            FROM df_ogv_fac
        )
        SELECT ems.*,
            ogv.EngineCategory, ogv.Tier,
            ogv.CH4 * ems.emissions AS CH4, 
            ogv.CO * ems.emissions AS CO, 
            ogv.CO2 * ems.emissions AS CO2, 
            ogv.DPM * ems.emissions AS DPM, 
            ogv.HC * ems.emissions AS HC, 
            ogv.N2O * ems.emissions AS N2O, 
            ogv.NOx * ems.emissions AS NOx, 
            ogv.PM10 * ems.emissions AS PM10, 
            ogv."PM2.5" * ems.emissions AS "PM2.5", 
            ogv.SOx * ems.emissions AS SOx,
            ogv.hfo_bsfc,
            ogv.mgo_bsfc,
            'eng' AS emission_scr,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 'Hotelling In Anchor'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 'Transit In'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 'Manoeuvring Out'
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 'Berth Manoeuvring'
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 'Hotelling At Berth'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa    -- emission factor adjustment for CO             	
        FROM emissions ems
        LEFT JOIN ogv ON ogv.EngineType = ems.mainenginetype 
            AND (ogv.MinYearRange <= ems.yearofbuild
            AND ogv.MaxYearRange > ems.yearofbuild)
            AND (ogv.MinRPM <= ems.mainenginerpm
            AND ogv.MaxRPM > ems.mainenginerpm) 
        WHERE primemoverdescriptivenarrative == 'Non Propelled'
            AND ems.mainenginetype IS NOT NULL
            AND ems.mainenginerpm IS NOT NULL
            AND ems.yearofbuild IS NOT NULL
            AND  ems.zonelimit >= 0  
        ORDER BY mmsi, ts      
    ''').fetchdf()


    logging.info('calculate emission for aux generator...')
    aux_mgo_emissions = duckdb.sql(f'''
        WITH aux AS (
            SELECT *
            FROM df_aux_mgo_fac
        )
        SELECT ems.*,
            aux.EngineCategory, aux.Tier,
            aux.CH4 * ems.aux_emissions AS CH4, 
            aux.CO * ems.aux_emissions AS CO, 
            aux.CO2 * ems.aux_emissions AS CO2, 
            aux.DPM * ems.aux_emissions AS DPM, 
            aux.HC * ems.aux_emissions AS HC, 
            aux.N2O * ems.aux_emissions AS N2O, 
            aux.NOx * ems.aux_emissions AS NOx, 
            aux.PM10 * ems.aux_emissions AS PM10, 
            aux."PM2.5" * ems.aux_emissions AS "PM2.5", 
            aux.SOx * ems.aux_emissions AS SOx,
            aux.hfo_bsfc,
            aux.mgo_bsfc,
            'aux' AS emission_scr,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 'Hotelling In Anchor'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 'Transit In'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 'Manoeuvring Out'
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 'Berth Manoeuvring'
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 'Hotelling At Berth'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa    -- emission factor adjustment for CO             	
        FROM emissions ems
        LEFT JOIN aux ON (aux.MinYearRange <= ems.yearofbuild AND aux.MaxYearRange > ems.yearofbuild)
            AND (aux.MinRPM <= ems.mainenginerpm AND aux.MaxRPM > ems.mainenginerpm) 
        WHERE auxiliarygeneratorsdescriptivenarrative IS NOT NULL 
            AND ems.mainenginerpm IS NOT NULL
            AND ems.yearofbuild IS NOT NULL
            AND  ems.zonelimit >= 0 
        ORDER BY mmsi, ts      
    ''').fetchdf()


    aux_emissions = duckdb.sql(f'''
        WITH aux AS (
            SELECT *
            FROM df_aux_fac
        )
        SELECT ems.*,
            aux.EngineCategory, aux.Tier,
            aux.CH4 * ems.aux_emissions AS CH4, 
            aux.CO * ems.aux_emissions AS CO, 
            aux.CO2 * ems.aux_emissions AS CO2, 
            aux.DPM * ems.aux_emissions AS DPM, 
            aux.HC * ems.aux_emissions AS HC, 
            aux.N2O * ems.aux_emissions AS N2O, 
            aux.NOx * ems.aux_emissions AS NOx, 
            aux.PM10 * ems.aux_emissions AS PM10, 
            aux."PM2.5" * ems.aux_emissions AS "PM2.5", 
            aux.SOx * ems.aux_emissions AS SOx,
            aux.hfo_bsfc,
            aux.mgo_bsfc,
            'eng' AS emission_scr,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 'Hotelling In Anchor'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 'Transit In'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 'Manoeuvring Out'
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 'Berth Manoeuvring'
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 'Hotelling At Berth'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa    -- emission factor adjustment for CO             	
        FROM emissions ems
        LEFT JOIN aux ON (aux.MinYearRange <= ems.yearofbuild AND aux.MaxYearRange > ems.yearofbuild)
            AND (aux.MinRPM <= ems.mainenginerpm AND aux.MaxRPM > ems.mainenginerpm) 
        WHERE auxiliarygeneratorsdescriptivenarrative IS NULL 
            AND ems.mainenginerpm IS NOT NULL
            AND ems.yearofbuild IS NOT NULL
            AND  ems.zonelimit >= 0 
        ORDER BY mmsi, ts      
    ''').fetchdf()


    logging.info('calculate emission for boiler...')
    boi_mgo_emissions = duckdb.sql(f'''
        SELECT ems.*,
            'Auxiliary Boiler' AS EngineCategory, 
            NULL AS Tier,
            0.0 * ems.aux_emissions AS CH4, 
            1.26 * ems.aux_emissions AS CO, 
            474.2 * ems.aux_emissions AS CO2, 
            0.00 * ems.aux_emissions AS DPM, 
            0.00 * ems.aux_emissions AS HC, 
            0.075 * ems.aux_emissions AS N2O, 
            1.32 * ems.aux_emissions AS NOx, 
            0.035 * ems.aux_emissions AS PM10, 
            0.032 * ems.aux_emissions AS "PM2.5", 
            0.026 * ems.aux_emissions AS SOx,
            NULL AS hfo_bsfc,
            NULL AS mgo_bsfc,
            'boiler' AS emission_scr,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 'Hotelling In Anchor'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 'Transit In'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 'Manoeuvring Out'
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 'Berth Manoeuvring'
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 'Hotelling At Berth'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa    -- emission factor adjustment for CO             	
        FROM emissions ems
        WHERE auxiliarygeneratorsdescriptivenarrative IS NOT NULL 
            AND ems.mainenginerpm IS NOT NULL
            AND ems.yearofbuild IS NOT NULL
            AND  ems.zonelimit >= 0 
        ORDER BY mmsi, ts      
    ''').fetchdf()


    boi_emissions = duckdb.sql(f'''
        SELECT ems.*,
            'Auxiliary Boiler' AS EngineCategory, 
            NULL AS Tier,
            0.002 * ems.aux_emissions AS CH4, 
            0.2 * ems.aux_emissions AS CO, 
            962.0 * ems.aux_emissions AS CO2, 
            0.00 * ems.aux_emissions AS DPM, 
            0.1 * ems.aux_emissions AS HC, 
            0.075 * ems.aux_emissions AS N2O, 
            1.97 * ems.aux_emissions AS NOx, 
            0.202 * ems.aux_emissions AS PM10, 
            0.186 * ems.aux_emissions AS "PM2.5", 
            0.587 * ems.aux_emissions AS SOx,
            NULL AS hfo_bsfc,
            NULL AS mgo_bsfc,
            'boiler' AS emission_scr,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 'Hotelling In Anchor'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 'Transit In'
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 'Manoeuvring Out'
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 'Berth Manoeuvring'
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 'Hotelling At Berth'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog < 0.5 THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5) AND ems.sog >= 0.5 AND ems.sog <= (enginespeed * 1.0) AND (ems.cog >= 0 AND ems.cog < 180) THEN 1.0
                WHEN ems.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND ems.sog >= 7.0 AND (ems.cog >= 200 AND ems.cog < 360) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND (ems.sog > 0.3 AND ems.sog < 7.0) AND ((ems.cog >= 200 AND ems.cog < 360) OR (ems.cog >= 0 AND ems.cog < 200)) THEN 0.59
                WHEN ems.zonelimit IN (10, 11, 12) AND ems.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa    -- emission factor adjustment for CO             	
        FROM emissions ems
        WHERE auxiliarygeneratorsdescriptivenarrative IS NULL 
            AND ems.mainenginerpm IS NOT NULL
            AND ems.yearofbuild IS NOT NULL
            AND  ems.zonelimit >= 0 
        ORDER BY mmsi, ts      
    ''').fetchdf()


    logging.info('combine all data...')
    all_emissions = duckdb.sql(f'''
        SELECT *, CO * efa AS CO_EFA
        FROM oil_emissions

        UNION ALL

        SELECT *, CO * efa AS CO_EFA
        FROM ogv_emissions   

        UNION ALL

        SELECT *, CO * efa AS CO_EFA
        FROM aux_mgo_emissions    

        UNION ALL

        SELECT *, CO * efa AS CO_EFA
        FROM aux_emissions        

        UNION ALL

        SELECT *, CO * efa AS CO_EFA
        FROM boi_mgo_emissions    

        UNION ALL

        SELECT *, CO * efa AS CO_EFA
        FROM boi_emissions       
    ''').fetchdf()


    logging.info('apply load adjustment...')
    ogv_la_MAN = duckdb.sql(f'''
        SELECT ogv.mmsi, ogv.navStatus, ogv.navStatusDesc, ogv.sog, ogv.cog, ogv.rot,
            ogv.trueHeading, ogv.ts, ogv.next_ts, ogv.ts::DATE as optdate, ogv.opttime, ogv.longitude, ogv.latitude, ogv.next_long,
            ogv.next_lat, ogv.imoshipno, ogv.maritimemobileserviceidentitymmsinumber,
            ogv.shipname, ogv.exname, ogv.callsign, ogv.flagname, ogv.shiptype, ogv.yearofbuild,
            ogv.grosstonnage, ogv.nettonnage, ogv.depth, ogv.draught, ogv.mainenginedesigner,
            ogv.mainenginerpm, ogv.mainenginetype, ogv.numberofallengines,
            ogv.numberofauxiliaryengines, ogv.primemoverdescriptivenarrative,
            ogv.primemoverdescriptiveoverviewnarrative, ogv.propulsiontype,
            ogv.numberofpropulsionunits, ogv.auxiliarygeneratorsdescriptivenarrative,
            ogv.numberofstroke, ogv.mcr, ogv.rpm, ogv.maxspeed, ogv.servicespeed, ogv.speed,
            ogv.consumption, ogv.enginespeed, ogv.distance_nm, ogv.loadfactor, ogv.emissions,
            ogv.EngineCategory, ogv.Tier, ogv.zonelimit, ogv.hfo_bsfc, ogv.mgo_bsfc, ogv.emission_scr, ogv.vessel_act,
            la.load, 
            CASE 
                WHEN la.CH4 IS NOT NULL THEN ogv.CH4 * la.CH4
                ELSE ogv.CH4
            END AS CH4,  
            CASE 
                WHEN la.CO IS NOT NULL THEN ogv.CO_EFA * la.CO
                ELSE ogv.CO_EFA
            END AS CO, 
            CASE 
                WHEN la.CO2 IS NOT NULL THEN ogv.CO2 * la.CO2
                ELSE ogv.CO2
            END AS CO2,    
            CASE 
                WHEN la.DPM IS NOT NULL THEN ogv.DPM * la.DPM
                ELSE ogv.DPM
            END AS DPM, 
            CASE 
                WHEN la.HC IS NOT NULL THEN ogv.HC * la.HC
                ELSE ogv.HC
            END AS HC, 
            CASE 
                WHEN la.N2O IS NOT NULL THEN ogv.N2O * la.N2O
                ELSE ogv.N2O
            END AS N2O,     
            CASE 
                WHEN la.NOx IS NOT NULL THEN ogv.NOx * la.NOx
                ELSE ogv.NOx 
            END AS NOx,  
            CASE 
                WHEN la.PM IS NOT NULL THEN ogv.PM10 * la.PM
                ELSE ogv.PM10
            END AS PM10,  
            CASE 
                WHEN la."PM2.5" IS NOT NULL THEN ogv."PM2.5" * la."PM2.5"
                ELSE ogv."PM2.5"
            END AS "PM2.5",                                                              
            CASE 
                WHEN la.SOx IS NOT NULL THEN ogv.SOx * la.SOx
                ELSE ogv.SOx 
            END AS SOx
        FROM all_emissions ogv
        LEFT JOIN df_la_man la ON la.enginedesign = ogv.mainenginedesigner
            AND la.load = ROUND(ogv.loadfactor, 1)::INTEGER
            AND (la.minYear <= ogv.yearofbuild AND la.maxYear > ogv.yearofbuild)
        --WHERE ogv.mainenginedesigner = 'Cummins' and ogv.shiptype like '%Platform Supply%'
    ''').fetchdf()



    # --------------------------------
    #     Harbor Craft's emission 
    # --------------------------------
    df_ais_lloyds_hc = duckdb.sql(f'''
        SELECT ais.*,
        lloyds.*,
        CASE
            WHEN lloyds.maxspeed is null OR lloyds.maxspeed = 0 THEN lloyds.servicespeed
            ELSE lloyds.maxspeed
        END AS enginespeed,
        DATEDIFF('second', ts, next_ts) AS opttime,
        ST_Distance_Spheroid(ST_Point(ais.latitude, ais.longitude), ST_Point(ais.next_lat, ais.next_long)) / 1852 AS distance_nm,
        CASE
            WHEN lloyds.shiptype = 'Tug' THEN 0.16
            WHEN lloyds.shiptype = 'Pilot Vessel' THEN 0.33
        END AS mainenginelf,
        CASE
            WHEN lloyds.shiptype = 'Tug' THEN 0.34
            WHEN lloyds.shiptype = 'Pilot Vessel' THEN 0.32
        END AS auxenginelf,  
        CASE
            WHEN lloyds.shiptype = 'Tug' THEN 14
            WHEN lloyds.shiptype = 'Pilot Vessel' THEN 28
        END AS mainengineuselife,
        CASE
            WHEN lloyds.shiptype = 'Tug' THEN 16
            WHEN lloyds.shiptype = 'Pilot Vessel' THEN 28
        END AS auxengineuselife, 
        CASE
            WHEN auxloadfactor >= 25 AND auxloadfactor < 51 THEN 0.31
            WHEN auxloadfactor >= 51 AND auxloadfactor < 251 THEN 0.44
            WHEN auxloadfactor >= 251 THEN 0.67
        END AS dfac_pm,
        CASE
            WHEN auxloadfactor >= 25 AND auxloadfactor < 51 THEN 0.06
            WHEN auxloadfactor >= 51 AND auxloadfactor < 251 THEN 0.14
            WHEN auxloadfactor >= 251 THEN 0.21
        END AS dfac_nox,
        CASE
            WHEN auxloadfactor >= 25 AND auxloadfactor < 51 THEN 0.06
            WHEN auxloadfactor >= 51 AND auxloadfactor < 251 THEN 0.14
            WHEN auxloadfactor >= 251 THEN 0.21
        END AS dfac_n2o,      
        CASE
            WHEN auxloadfactor >= 25 AND auxloadfactor < 51 THEN 0.41
            WHEN auxloadfactor >= 51 AND auxloadfactor < 251 THEN 0.16
            WHEN auxloadfactor >= 251 THEN 0.25
        END AS dfac_co,
        CASE
            WHEN auxloadfactor >= 25 AND auxloadfactor < 51 THEN 0.51
            WHEN auxloadfactor >= 51 AND auxloadfactor < 251 THEN 0.28
            WHEN auxloadfactor >= 251 THEN 0.44
        END AS dfac_hc,  
        CASE
            WHEN auxloadfactor >= 25 AND auxloadfactor < 51 THEN 0.51
            WHEN auxloadfactor >= 51 AND auxloadfactor < 251 THEN 0.28
            WHEN auxloadfactor >= 251 THEN 0.44
        END AS dfac_ch4                        
        FROM df_ais ais
        LEFT JOIN df_lloyds lloyds ON lloyds.maritimemobileserviceidentitymmsinumber = ais.mmsi
        WHERE lloyds.shiptype IN ('Pilot Vessel', 'Tug')
        --WHERE ais.sog > 0 AND lloyds.mcr IS NOT NULL 
        --AND (lloyds.maxspeed is null OR lloyds.maxspeed = 0) 
        --AND (lloyds.servicespeed is null OR lloyds.servicespeed = 0)
        ORDER BY ais.mmsi, ais.ts
    ''').fetchdf()


    # ---------------------------------
    #     Harbor Craft - main engine
    # ---------------------------------
    # simplified formula
    # hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.PM10 + (dfac_pm * zh.PM10) * (((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild)/ hc.mainengineuselife)) * fcf.PM10 AS PM10_2

    hc_eng_emissions = duckdb.sql(f'''
        WITH hc_zh AS (
            SELECT *
            FROM df_hc_ems_factor_pro
        ),
        hc_fcf AS (
            SELECT *
            FROM hc_ulsd_fcf_df
        )
        SELECT hc.*,
            'Harbor Craft Main Engine' AS EngineCategory,
            NULL AS Tier,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.CH4 + (dfac_pm * zh.CH4)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.CH4 AS CH4,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.CO + (dfac_pm * zh.CO)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.CO AS CO,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.CO2 + (dfac_pm * zh.CO2)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.CO2 AS CO2,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * 0.00552 * fcf.DPM AS DPM,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.HC + (dfac_pm * zh.HC)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.HC AS HC,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.N2O + (dfac_pm * zh.N2O)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.N2O AS N2O,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.NOx + (dfac_pm * zh.NOx)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.NOx AS NOx,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh.PM10 + (dfac_pm * zh.PM10)/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.PM10 AS PM10,
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * (zh."PM2.5" + (dfac_pm * zh."PM2.5")/((hc.opttime / 3600) * hc.mainengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf."PM2.5" AS "PM2.5",
            hc.mcr * (hc.opttime / 3600) * hc.mainenginelf * 0.00552 * fcf.SOx AS SOx,
            NULL AS hfo_bsfc,
            NULL AS mgo_bsfc,
            'eng' AS emission_scr,
            CASE
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog < 0.5 THEN 'Others'
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog >= 0.5 AND hc.sog <= (enginespeed * 1.0) AND (hc.cog >= 0 AND hc.cog < 180) THEN 'Others'
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND hc.sog >= 7.0 AND (hc.cog >= 200 AND hc.cog < 360) THEN 'Others'
                WHEN hc.zonelimit IN (10, 11, 12) AND (hc.sog > 0.3 AND hc.sog < 7.0) AND ((hc.cog >= 200 AND hc.cog < 360) OR (hc.cog >= 0 AND hc.cog < 200)) THEN 'Others'
                WHEN hc.zonelimit IN (10, 11, 12) AND hc.sog <= 0.3 THEN 'Others'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog < 0.5 THEN 1.0
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog >= 0.5 AND hc.sog <= (enginespeed * 1.0) AND (hc.cog >= 0 AND hc.cog < 180) THEN 1.0
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND hc.sog >= 7.0 AND (hc.cog >= 200 AND hc.cog < 360) THEN 1.0
                WHEN hc.zonelimit IN (10, 11, 12) AND (hc.sog > 0.3 AND hc.sog < 7.0) AND ((hc.cog >= 200 AND hc.cog < 360) OR (hc.cog >= 0 AND hc.cog < 200)) THEN 1.0
                WHEN hc.zonelimit IN (10, 11, 12) AND hc.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa,    -- emission factor adjustment for CO   
            hc.mainenginelf AS loadfactor,
            (hc.mcr * mainenginelf * (hc.opttime / 3600)) as emissions       	
        FROM df_ais_lloyds_hc hc
        LEFT JOIN hc_zh zh ON zh.MinYearRange <= hc.yearofbuild AND zh.MaxYearRange > hc.yearofbuild
        LEFT JOIN hc_fcf fcf ON fcf.MinYearRange <= hc.yearofbuild AND fcf.MaxYearRange > hc.yearofbuild
        WHERE primemoverdescriptivenarrative IS NOT NULL
            AND primemoverdescriptivenarrative != 'Non Propelled' 
            AND hc.yearofbuild IS NOT NULL 
            AND  hc.zonelimit >= 0   
        ORDER BY mmsi, ts      
    ''').fetchdf()


    # ---------------------------------------
    #     Harbor Craft - auxiliary engine
    # ---------------------------------------
    hc_aux_emissions = duckdb.sql(f'''
        WITH hc_zh AS (
            SELECT *
            FROM df_hc_ems_factor_aux
        ),
        hc_fcf AS (
            SELECT *
            FROM hc_ulsd_fcf_df
        )
        SELECT hc.*,
            'Harbor Craft Aux Engine' AS EngineCategory,
            NULL AS Tier,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.CH4 + (dfac_pm * zh.CH4)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.CH4 AS CH4,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.CO + (dfac_pm * zh.CO)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.CO AS CO,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.CO2 + (dfac_pm * zh.CO2)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.CO2 AS CO2,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * 0.00552 * fcf.DPM AS DPM,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.HC + (dfac_pm * zh.HC)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.HC AS HC,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.N2O + (dfac_pm * zh.N2O)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.N2O AS N2O,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.NOx + (dfac_pm * zh.NOx)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.NOx AS NOx,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh.PM10 + (dfac_pm * zh.PM10)/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf.PM10 AS PM10,
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * (zh."PM2.5" + (dfac_pm * zh."PM2.5")/((hc.opttime / 3600) * hc.auxengineuselife) * ((hc.opttime / 3600) * ((EXTRACT(YEAR FROM CURRENT_DATE)) - hc.yearofbuild))) * fcf."PM2.5" AS "PM2.5",
            hc.auxloadfactor * (hc.opttime / 3600) * hc.auxenginelf * 0.00552 * fcf.SOx AS SOx,
            NULL AS hfo_bsfc,
            NULL AS mgo_bsfc,
            'aux' AS emission_scr,
            CASE
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog < 0.5 THEN 'Others'
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog >= 0.5 AND hc.sog <= (enginespeed * 1.0) AND (hc.cog >= 0 AND hc.cog < 180) THEN 'Others'
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND hc.sog >= 7.0 AND (hc.cog >= 200 AND hc.cog < 360) THEN 'Others'
                WHEN hc.zonelimit IN (10, 11, 12) AND (hc.sog > 0.3 AND hc.sog < 7.0) AND ((hc.cog >= 200 AND hc.cog < 360) OR (hc.cog >= 0 AND hc.cog < 200)) THEN 'Others'
                WHEN hc.zonelimit IN (10, 11, 12) AND hc.sog <= 0.3 THEN 'Others'
                ELSE 'Others'
            END AS vessel_act,
            CASE
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog < 0.5 THEN 1.0
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5) AND hc.sog >= 0.5 AND hc.sog <= (enginespeed * 1.0) AND (hc.cog >= 0 AND hc.cog < 180) THEN 1.0
                WHEN hc.zonelimit IN (0, 1, 2, 3, 4, 5, 10, 11, 12) AND hc.sog >= 7.0 AND (hc.cog >= 200 AND hc.cog < 360) THEN 1.0
                WHEN hc.zonelimit IN (10, 11, 12) AND (hc.sog > 0.3 AND hc.sog < 7.0) AND ((hc.cog >= 200 AND hc.cog < 360) OR (hc.cog >= 0 AND hc.cog < 200)) THEN 1.0
                WHEN hc.zonelimit IN (10, 11, 12) AND hc.sog <= 0.3 THEN 1.0
                ELSE 1.0
            END AS efa,    -- emission factor adjustment for CO   
            hc.auxenginelf AS loadfactor,
            (hc.auxloadfactor * auxenginelf * (hc.opttime / 3600)) as emissions       	
        FROM df_ais_lloyds_hc hc
        LEFT JOIN hc_zh zh ON zh.MinYearRange <= hc.yearofbuild AND zh.MaxYearRange > hc.yearofbuild
        LEFT JOIN hc_fcf fcf ON fcf.MinYearRange <= hc.yearofbuild AND fcf.MaxYearRange > hc.yearofbuild
        WHERE primemoverdescriptivenarrative IS NOT NULL
            AND auxiliarygeneratorsdescriptivenarrative IS NOT NULL 
            AND hc.yearofbuild IS NOT NULL 
            AND  hc.zonelimit >= 0   
        ORDER BY mmsi, ts      
    ''').fetchdf()


    hc_ems = duckdb.sql(f'''
        SELECT ogv.mmsi, ogv.navStatus, ogv.navStatusDesc, ogv.sog, ogv.cog, ogv.rot,
            ogv.trueHeading, ogv.ts, ogv.next_ts, ogv.ts::DATE as optdate, ogv.opttime, ogv.longitude, ogv.latitude, ogv.next_long,
            ogv.next_lat, ogv.imoshipno, ogv.maritimemobileserviceidentitymmsinumber,
            ogv.shipname, ogv.exname, ogv.callsign, ogv.flagname, ogv.shiptype, ogv.yearofbuild,
            ogv.grosstonnage, ogv.nettonnage, ogv.depth, ogv.draught, ogv.mainenginedesigner,
            ogv.mainenginerpm, ogv.mainenginetype, ogv.numberofallengines,
            ogv.numberofauxiliaryengines, ogv.primemoverdescriptivenarrative,
            ogv.primemoverdescriptiveoverviewnarrative, ogv.propulsiontype,
            ogv.numberofpropulsionunits, ogv.auxiliarygeneratorsdescriptivenarrative,
            ogv.numberofstroke, ogv.mcr, ogv.rpm, ogv.maxspeed, ogv.servicespeed, ogv.speed,
            ogv.consumption, ogv.enginespeed, ogv.distance_nm, ogv.loadfactor, ogv.emissions,
            ogv.EngineCategory, ogv.Tier, ogv.zonelimit, ogv.hfo_bsfc, ogv.mgo_bsfc, ogv.emission_scr, ogv.vessel_act,
            NULL AS load, ogv.CH4, ogv.CO, ogv.CO2, ogv.DPM, ogv.HC, ogv.N2O, ogv.NOx, ogv.PM10, ogv."PM2.5", ogv.SOx 
        FROM hc_eng_emissions ogv

        UNION ALL

        SELECT ogv.mmsi, ogv.navStatus, ogv.navStatusDesc, ogv.sog, ogv.cog, ogv.rot,
            ogv.trueHeading, ogv.ts, ogv.next_ts, ogv.ts::DATE as optdate, ogv.opttime, ogv.longitude, ogv.latitude, ogv.next_long,
            ogv.next_lat, ogv.imoshipno, ogv.maritimemobileserviceidentitymmsinumber,
            ogv.shipname, ogv.exname, ogv.callsign, ogv.flagname, ogv.shiptype, ogv.yearofbuild,
            ogv.grosstonnage, ogv.nettonnage, ogv.depth, ogv.draught, ogv.mainenginedesigner,
            ogv.mainenginerpm, ogv.mainenginetype, ogv.numberofallengines,
            ogv.numberofauxiliaryengines, ogv.primemoverdescriptivenarrative,
            ogv.primemoverdescriptiveoverviewnarrative, ogv.propulsiontype,
            ogv.numberofpropulsionunits, ogv.auxiliarygeneratorsdescriptivenarrative,
            ogv.numberofstroke, ogv.mcr, ogv.rpm, ogv.maxspeed, ogv.servicespeed, ogv.speed,
            ogv.consumption, ogv.enginespeed, ogv.distance_nm, ogv.loadfactor, ogv.emissions,
            ogv.EngineCategory, ogv.Tier, ogv.zonelimit, ogv.hfo_bsfc, ogv.mgo_bsfc, ogv.emission_scr, ogv.vessel_act,
            NULL AS load, ogv.CH4, ogv.CO, ogv.CO2, ogv.DPM, ogv.HC, ogv.N2O, ogv.NOx, ogv.PM10, ogv."PM2.5", ogv.SOx 
        FROM hc_aux_emissions ogv    
    ''').fetchdf()



    # --------------------------------
    #     saving data to database
    # --------------------------------
    logging.info('saving data to database...')
    save_to_db = duckdb.sql(f'''
        SELECT optdate AS ems_date, mmsi,	flagname, shiptype, zonelimit, emission_scr, vessel_act,
        SUM(CH4) AS CH4,
        SUM(CO) AS CO,	
        SUM(CO2) AS CO2,
        SUM(DPM) AS DPM,
        SUM(HC) AS HC,	
        SUM(N2O) AS N2O,
        SUM(NOx) AS NOx,	
        SUM(PM10) AS PM10,
        SUM("PM2.5") AS "PM2.5",
        SUM(SOx) AS SOx
        FROM ogv_la_MAN
        WHERE emissions > 0 AND vessel_act != 'Others'
        GROUP BY ems_date, mmsi, flagname, shiptype, zonelimit, emission_scr, vessel_act
        ORDER BY shiptype
    ''').fetchdf()

    save_hc_to_db = duckdb.sql(f'''
        SELECT optdate AS ems_date, mmsi, flagname, shiptype, zonelimit, emission_scr, vessel_act,
        SUM(CH4) AS CH4,
        SUM(CO) AS CO,	
        SUM(CO2) AS CO2,
        SUM(DPM) AS DPM,
        SUM(HC) AS HC,	
        SUM(N2O) AS N2O,
        SUM(NOx) AS NOx,	
        SUM(PM10) AS PM10,
        SUM("PM2.5") AS "PM2.5",
        SUM(SOx) AS SOx
        FROM hc_ems
        --WHERE emissions > 0 AND vessel_act != 'Others'
        GROUP BY ems_date, mmsi, flagname, shiptype, zonelimit, emission_scr, vessel_act
        ORDER BY shiptype
    ''').fetchdf()    

    save_to_db.to_sql("glomeep", con=savedata_pgEngine, if_exists='append', index=False) 
    save_hc_to_db.to_sql("glomeep", con=savedata_pgEngine, if_exists='append', index=False)
