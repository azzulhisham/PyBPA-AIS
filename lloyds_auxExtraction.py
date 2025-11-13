import ollama
import json
import gc
import logging

import pandas as pd

from sqlmodel import SQLModel, create_engine
from sqlalchemy import text
from urllib.parse import quote

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


OLLAMA_API = "http://localhost:11434/api/chat"
HEADERS = {"Content-Type": "application/json"}
MODEL = "llama3:latest"


pswd = 'm4r1t1m3'
encoded_password = quote(pswd)
DATABASE_URL = f"postgresql://postgresadmin:{encoded_password}@marineai.cxwk8yige5f2.ap-southeast-5.rds.amazonaws.com:5432/pnav"


def extract_auxiliary_det(prompt):
    system_prompt = '''
        You are an assistant that analyzes a given context which contains auxiliary generators information of a vessel from Lloyds. 
        Extract the information throughroughly, ignore the matrics, return null and ignore any remarks when if it is not found or not provided. 
        Find the following information from the given context:
            1. design
            2. number of stroke
            3. number of cylinder (cy)
            4. mcr
            5. distillate fuel 
            6. residual fuel
            7. lng fuel
             
        For the number of stroke and the number of cylinder, these value should be obtain from the field itself, not from the model. If you are not sure, just return null value.     
        Return the data in JSON object which must have the 'design', 'numberofstroke', 'numberofcylinder', 'mcr', 'distillate', 'residual' key.
        Remember to check the given context in depth, there might have more set of data. Find the value from the given context only. 
        return all of them (DO NOT REPEAT THE SAME THING AND DO NOT GIVE COMMENT OR REMARK) in a form of JSON Listing as the following example (not more than that, no explaination):

        [
            {
                "design" : place the design value here (it should always a string value which having quatation mark in JSON). If not found then return null,
                "numberofstroke" : place the number of stroke here (its value should be a real integer only without the unit),
                "numberofcylinder" : place the number of cylinder (cy) here (its value should be a real integer only without the unit),
                "mcr" : place the mcr value in kW here but without the unit,
                "distillate": the distillate fuel bunkering value here (its value should be a float or number only without the unit),
                "residual": the residual fuel bunkering value here (its value should be a float or number only without the unit),
                "lng": the lng fuel bunkering value here (its value should be a float or number only without the unit),
            }           
        ]    
    '''

    user_prompt = prompt

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    response = ollama.chat(
        model=MODEL, 
        messages=messages
    )

    jsonstr = response['message']['content']
    json_obj = jsonstr[jsonstr.index('['):jsonstr.index(']') + 1]

    return json_obj


def get_pgEngine():
    engine = create_engine(
        DATABASE_URL, 
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,  # seconds    
        # echo=True
    )  # echo=True for logging SQL

    return engine


def get_lloyds_aux_data_mmsi():
    query = text("""
        SELECT al.maritimemobileserviceidentitymmsinumber, al.auxiliarygeneratorsdescriptivenarrative, al.bunkersdescriptivenarrative, ale.*
        FROM public.ais_lloyds al
        LEFT JOIN public.ais_lloyds_aux ale on ale.mmsi = al.maritimemobileserviceidentitymmsinumber
        WHERE ale.mmsi IS null and al.auxiliarygeneratorsdescriptivenarrative is not null
        ORDER BY al.maritimemobileserviceidentitymmsinumber
    """)

    df = pd.read_sql(query, con=get_pgEngine())      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results 


def get_lloyds_aux_data():
    query = text("""
        SELECT DISTINCT auxiliarygeneratorsdescriptivenarrative, bunkersdescriptivenarrative
        FROM public.ais_lloyds
        ORDER BY auxiliarygeneratorsdescriptivenarrative
    """)

    df = pd.read_sql(query, con=get_pgEngine())      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results  


def get_ais_mmsi(prompt):
    query = text(f"""
        SELECT DISTINCT maritimemobileserviceidentitymmsinumber
        FROM public.ais_lloyds
        where auxiliarygeneratorsdescriptivenarrative = '{prompt}'
    """)

    df = pd.read_sql(query, con=get_pgEngine())      
    results = df.to_dict(orient='records') 

    del df
    gc.collect()       
    
    return results


def save_data_to_sql(payloads):
    # save to db
    toDb = pd.DataFrame.from_dict(payloads)
    toDb.to_sql("ais_lloyds_aux", con=get_pgEngine(), if_exists='append', index=False) 


def main():
    # 0 - from_start
    # 1 - retreat
    run_type = 1

    logging.info('getting engine data from db......')
    engines_data = get_lloyds_aux_data() if run_type == 0 else get_lloyds_aux_data_mmsi()
    item_to_commit = []

    skip = -1
    skip_when_equal = ''

    try:
        for idx, i in enumerate(engines_data):
            if idx <= skip: continue
            if (skip_when_equal == i['auxiliarygeneratorsdescriptivenarrative'] or i['auxiliarygeneratorsdescriptivenarrative'] == None) and run_type == 0: continue

            skip_when_equal = i['auxiliarygeneratorsdescriptivenarrative']

            # acquire LLM to extract engine info
            logging.info('extracting data......')

            prompt = f"{i['auxiliarygeneratorsdescriptivenarrative'] if i['auxiliarygeneratorsdescriptivenarrative'] != None else ''}   {'Bunkering' if i['bunkersdescriptivenarrative'] != None and i['bunkersdescriptivenarrative'] != '' else '' } {i['bunkersdescriptivenarrative']}"
            result = extract_auxiliary_det(prompt=prompt.strip())

            logging.info(f"extracted {idx} :: {prompt}")
            logging.info(result)

            if result:
                logging.info('checking data......')
                payload = json.loads(result.replace('±', ''))

                proceed = True
                for p in payload:
                    if p['mcr'] == None: proceed = False

                if not proceed:
                    ext =  extract_auxiliary_det(prompt=prompt.strip())
                    payload = json.loads(ext)


                if run_type == 0:
                    mmsi = get_ais_mmsi(i['auxiliarygeneratorsdescriptivenarrative'])
                    logging.info(f'populate result for {mmsi}......')

                    if isinstance(mmsi, list):
                        for n in mmsi:
                            if isinstance(payload, list):
                                for p in payload:
                                    if p['design'] == 'None': p['design'] = None
                                    p.update({'mmsi': n['maritimemobileserviceidentitymmsinumber']})
                                    item_to_commit.append(p.copy())
                            else:
                                payload.update({'mmsi': n['maritimemobileserviceidentitymmsinumber']})
                                item_to_commit.append(payload.copy())

                    else:
                        tmp = {'mmsi': mmsi['maritimemobileserviceidentitymmsinumber']}

                        if isinstance(payload, list):
                            for p in payload:
                                p.update({'mmsi': n['maritimemobileserviceidentitymmsinumber']})
                                item_to_commit.append(p.copy())
                        else:
                            payload.update({'mmsi': n['maritimemobileserviceidentitymmsinumber']})
                            item_to_commit.append(payload.copy())

                else:
                    tmp = {'mmsi': i['maritimemobileserviceidentitymmsinumber']}
                    if isinstance(payload, list):
                        for p in payload:
                            p.update(tmp)
                            item_to_commit.append(p.copy())
                    else:
                        payload.update(tmp)
                        item_to_commit.append(payload.copy())                

            
            if len(item_to_commit) >= (10 if run_type == 0 else 1):
                logging.info('saving data......')
                save_data_to_sql(item_to_commit)  
                item_to_commit.clear()
                item_to_commit = []

            logging.info(f'out of {len(engines_data)}, {idx} + 1 had done......')  
            

        if len(item_to_commit) > 0:
            logging.info('finalising -- saving data......')
            save_data_to_sql(item_to_commit)  
            item_to_commit.clear()
            item_to_commit = []

        logging.info(f'all {len(engines_data)} done......')   

    except Exception as e:
        print(f'Error :: {e}')
        print(idx, i)



if __name__ == '__main__':
    main()

    # prompt = 'Design: Caterpillar, Engine Builder: Caterpillar 3 x C9, 4 Stroke 6Cy. 112 x 149   Bunkering Fuel: distillate fuel: 0 cu m, residual fuel: 255 cu m'

    # result = extract_auxiliary_det(prompt)

    # payload = json.loads(result)
    # print(type(payload))
    # print(payload)