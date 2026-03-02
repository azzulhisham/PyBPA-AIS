import ollama
import json
import gc
import time
import logging

import pandas as pd

from openai import OpenAI
from sqlmodel import SQLModel, create_engine
from sqlalchemy import text
from urllib.parse import quote

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


OLLAMA_API = "http://localhost:11434/api/chat"
HEADERS = {"Content-Type": "application/json"}
MODEL = "llama3:latest"

gemini_api_key = 'AIzaSyD2XCH9qPGwrT17n0egIyiM-Hu0HOK6FME'   
ollama_api_key = '' 

pswd = 'm4r1t1m3'
encoded_password = quote(pswd)
DATABASE_URL = f"postgresql://postgresadmin:{encoded_password}@marineai2.cxwk8yige5f2.ap-southeast-5.rds.amazonaws.com:5432/pnav"


def extract_engine_det(prompt):
    system_prompt = '''
        You are an assistant that analyzes the contents of a vessel information from Lloyds. 
        Extract the engine information, ignore the matrics, return null and ignore any remarks when if it is not found or not provided. 
        Then respond in JSON object only as below (not more than that, no explaination)
        where there must have the 'enginedesign', 'numberofstroke', 'mcr', 'csr', 'rpm', 'maxspeed', 'servicespeed', 'speed', 'consumption' key as the following example:

        {
            "enginedesign" : place the engine design value here (it should be a string value),
            "numberofstroke" : place the number of stroke value here without the unit,
            "mcr" : place the mcr value in kW here but without the unit,
            "csr": place the csr value in kW here but without the unit,
            "rpm": place the rpm value here also without the unit,
            "maxspeed": put the maximum speed here (its value should be a float or number only without the unit),
            "servicespeed": the service speed here (its value should be a float or number only without the unit),
            "speed": if you found the speed & consumption then place the speed value here (its value should be a float or number only without the unit),
            "consumption": if you know the speed & consumption then place here how many consumption value in tonnes per day (its value should be a float or number only without the unit)
        }    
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
    json_obj = jsonstr[jsonstr.index('{'):jsonstr.index('}') + 1]

    return json_obj


def extract_engine_det_using_incomplete_data(vessel_det, prompt):
    messages = [
        {"role": "system", "content": "User your expertise to answer the question."},
        {"role": "user", "content": f'''
        {vessel_det}

        Given above is an engine information of a vessel.
        Calculate or estimate what is the mcr, max speed, service speed of the engine?
        respond in JSON object only as below:        
        ''' +
        
        '''
        {
            "enginedesign" : place the engine design value here, it is a string, should enclosed with double quotes (no remark),
            "numberofstroke" : place the number of stroke value here without the unit (no remark),
            "mcr" : place the mcr value in kW here but without the unit (no remark),
            "csr": place the csr value in kW here but without the unit (no remark),
            "rpm": place the rpm value here also without the unit (no remark),
            "maxspeed": put the maximum speed in knots here but without the unit (no remark),
            "servicespeed": put the service speed in knots here but without the unit (no remark)
        }        
        '''
        }
    ]     

    response = ollama.chat(
        model=MODEL, 
        messages=messages
    )

    jsonstr = response['message']['content']
    json_obj = None

    if '{' and '}' in jsonstr:
        json_obj = jsonstr[jsonstr.index('{'):jsonstr.index('}') + 1]


    return json_obj


    # ------   Using Gemini   ------
    # gemini = OpenAI(api_key=gemini_api_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/")
    # model_name = "gemini-2.0-flash"

    # messages = [
    #     {"role": "system", "content": "User your expertise to answer the question."},
    #     {"role": "user", "content": f'''
    #     {vessel_det}

    #     Given above is an engine information of a vessel.
    #     what is the mcr, max speed, service?
    #     respond in JSON object only.
    #     '''}
    # ] 

    # response = gemini.chat.completions.create(model=model_name, messages=messages)
    # answer = response.choices[0].message.content  

    # return answer   



def extract_engine_speed_det(vessel_det, prompt):
    messages = [
        {"role": "system", "content": "User your expertise to answer the question."},
        {"role": "user", "content": f'''
        {vessel_det}

        Given above is an engine information of a vessel.
        Calculate or estimate what is the max speed and service speed of the engine? (most probably below 30 knots)
        Respond in JSON object only as below:        
        ''' +
        
        '''
        {
            "maxspeed": put the maximum speed in knots here but without the unit (no remark),
            "servicespeed": put the service speed in knots here but without the unit (no remark)
        }        
        '''
        }
    ]     

    response = ollama.chat(
        model=MODEL, 
        messages=messages
    )

    jsonstr = response['message']['content']
    json_obj = None

    if '{' and '}' in jsonstr:
        json_obj = jsonstr[jsonstr.index('{'):jsonstr.index('}') + 1]


    return json_obj



def get_pgEngine():
    engine = create_engine(
        DATABASE_URL, 
        pool_size=10,
        max_overflow=20,
        pool_timeout=90,  # seconds    
        # echo=True
    )  # echo=True for logging SQL

    return engine


def get_lloyds_existing_engine_data(mmsi, pgEngine):
    query = text("""
        SELECT *
        FROM public.ais_lloyds_eng 
        WHERE mmsi = :mmsi
    """)

    # Define parameters
    params = {"mmsi": mmsi}

    df = pd.read_sql(query, con=pgEngine, params=params)      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results 


def get_lloyds_engine_data_missing_speed(pgEngine):
    query = text("""
        SELECT maritimemobileserviceidentitymmsinumber, primemoverdescriptivenarrative, primemoverdescriptiveoverviewnarrative, ale.*
        FROM public.ais_lloyds al
        LEFT JOIN public.ais_lloyds_eng ale on al.maritimemobileserviceidentitymmsinumber = ale.mmsi
        WHERE ale.maxspeed IS NULL AND ale.servicespeed IS NULL 
    """)

    df = pd.read_sql(query, con=pgEngine)      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results 


def get_lloyds_engine_data_missing_mcr(pgEngine):
    query = text("""
        SELECT maritimemobileserviceidentitymmsinumber, primemoverdescriptivenarrative, primemoverdescriptiveoverviewnarrative, ale.*
        FROM public.ais_lloyds al
        LEFT JOIN public.ais_lloyds_eng ale on al.maritimemobileserviceidentitymmsinumber = ale.mmsi
        WHERE (ale.mcr IS NULL OR ale.mcr = 0)
    """)

    df = pd.read_sql(query, con=pgEngine)      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results 


def get_lloyds_engine_data_mmsi(pgEngine):
    query = text("""
        SELECT al.maritimemobileserviceidentitymmsinumber, al.primemoverdescriptivenarrative, al.primemoverdescriptiveoverviewnarrative, ale.*
        FROM public.ais_lloyds al
        LEFT JOIN public.ais_lloyds_eng ale on ale.mmsi = al.maritimemobileserviceidentitymmsinumber
        WHERE ale.mcr IS null AND ale.maxspeed IS null AND ale.servicespeed IS null AND ale.mmsi IS null
            AND al.primemoverdescriptiveoverviewnarrative != 'Non Propelled'
        ORDER BY al.maritimemobileserviceidentitymmsinumber
    """)

    df = pd.read_sql(query, con=pgEngine)      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results 


def get_lloyds_engine_data(pgEngine):
    query = text("""
        SELECT DISTINCT primemoverdescriptivenarrative, primemoverdescriptiveoverviewnarrative
        FROM public.ais_lloyds
        where "created" >= '2026-01-01'
        ORDER BY primemoverdescriptivenarrative
    """)

    df = pd.read_sql(query, con=pgEngine)      
    results = df.to_dict(orient='records')  

    del df
    gc.collect()        
    
    return results  


def get_ais_mmsi(prompt, pgEngine):
    query = text(f"""
        SELECT maritimemobileserviceidentitymmsinumber
        FROM public.ais_lloyds
        where primemoverdescriptivenarrative = '{prompt}'
    """)

    df = pd.read_sql(query, con=pgEngine)      
    results = df.to_dict(orient='records') 

    del df
    gc.collect()       
    
    return results


def save_data_to_sql(payloads, pgEngine):
    # save to db
    toDb = pd.DataFrame.from_dict(payloads)

    try:
        toDb.to_sql("ais_lloyds_eng", con=pgEngine, if_exists='append', index=False) 

    except:
        time.sleep(15)
        toDb.to_sql("ais_lloyds_eng", con=pgEngine, if_exists='append', index=False) 



def update_sql_data(colName, colValue, mmsi, pgEngine):
    # Create a connection
    with pgEngine.connect() as conn:
        # Write your raw SQL UPDATE statement
        update_stmt = text(f"""
            UPDATE ais_lloyds_eng
            SET {colName} = :new_value
            WHERE mmsi = :mmsi
        """)

        # Execute the statement with parameters
        conn.execute(update_stmt, {
            "new_value": colValue,
            "mmsi": mmsi
        })

        # Commit the transaction
        print(f'Updating SQL...{colName} with {colValue} for {mmsi}')
        conn.commit()    


def main():
    # connect to postgres db
    pgEngine = get_pgEngine()


    # 0 - from_start - when the db is empty
    # 1 - retreat
    run_type = 1

    logging.info('getting engine data from db......')
    engines_data = get_lloyds_engine_data() if run_type == 0 else get_lloyds_engine_data_mmsi(pgEngine)
    item_to_commit = []

    skip = -1       # -1
    skip_when_equal = ''

    try:
        for idx, i in enumerate(engines_data):
            if idx <= skip: continue
            if skip_when_equal == i['primemoverdescriptivenarrative'] and run_type == 0: continue

            skip_when_equal = i['primemoverdescriptivenarrative']

            # acquire LLM to extract engine info
            logging.info('extracting data......')
            result = extract_engine_det(i['primemoverdescriptivenarrative'])

            logging.info(f"extracted {idx} :: {i['primemoverdescriptivenarrative']}")
            logging.info(result)

            if result:
                logging.info('checking data......')
                payload = json.loads(result)

                if 'tonnes' in i['primemoverdescriptivenarrative'] and  payload['consumption'] == None:
                    logging.info('retrying extract data......')
                    result = extract_engine_det(i['primemoverdescriptivenarrative'])
                    payload = json.loads(result)


                if payload['mcr'] == None and payload['csr'] == None:
                    ext =  extract_engine_det(i['primemoverdescriptiveoverviewnarrative'])
                    ext_payload = json.loads(ext)

                    if ext:
                        payload['enginedesign'] = ext_payload['enginedesign']
                        payload['mcr'] = ext_payload['mcr']
                        payload['csr'] = ext_payload['csr']


                if run_type == 0:
                    mmsi = get_ais_mmsi(i['primemoverdescriptivenarrative'], pgEngine)
                    logging.info(f'populate result for {mmsi}......')

                    if isinstance(mmsi, list):
                        for n in mmsi:
                            tmp = {'mmsi': n['maritimemobileserviceidentitymmsinumber']}
                            tmp.update(payload)
                            item_to_commit.append(tmp.copy())
                    else:
                        tmp = {'mmsi': mmsi['maritimemobileserviceidentitymmsinumber']}
                        tmp.update(payload)
                        item_to_commit.append(tmp.copy())
                else:
                    tmp = {'mmsi': i['maritimemobileserviceidentitymmsinumber']}
                    tmp.update(payload)
                    item_to_commit.append(tmp.copy())   
                    print(tmp)                

            
            if len(item_to_commit) >= (100 if run_type == 0 else 1):
                logging.info('saving data......')
                save_data_to_sql(item_to_commit, pgEngine)  
                item_to_commit.clear()
                item_to_commit = []

            logging.info(f'out of {len(engines_data)}, {idx} + 1 had done......')  


        
        if len(item_to_commit) > 0:
            logging.info('finalising -- saving data......')
            save_data_to_sql(item_to_commit, pgEngine)  
            item_to_commit.clear()
            item_to_commit = []

        logging.info(f'all {len(engines_data)} done......')   

    except Exception as e:
        print(f'Error :: {e}')
        print(idx, i)


def update_missing_mcr():
    pgEngine = get_pgEngine()

    update_cols = ['mcr', 'numberofstroke', 'maxspeed', 'servicespeed']
    engines_data = get_lloyds_engine_data_missing_mcr(pgEngine)
    
    for idx, i in enumerate(engines_data):
        if i['primemoverdescriptiveoverviewnarrative'].lower() == 'non propelled': continue

        existing_data = get_lloyds_existing_engine_data(i['maritimemobileserviceidentitymmsinumber'], pgEngine)
        print(f'existing data :: {existing_data}')

        extracted_data = extract_engine_det_using_incomplete_data(f"{i['primemoverdescriptiveoverviewnarrative']}\n\n{i['primemoverdescriptiveoverviewnarrative']}\n\n\n'---'", 'Answer the question according to your expertise.')
        print(extracted_data)

        if extracted_data != None and len(existing_data) > 0:
            try:
                payload = json.loads(extracted_data)
                print(payload)

                for c in update_cols:
                    if payload[c] != None:
                        if existing_data[0][c] == None or existing_data[0][c] == 0:
                            update_sql_data(c, payload[c], i['maritimemobileserviceidentitymmsinumber'], pgEngine)

            except:
                ...


def update_missing_speed():
    pgEngine = get_pgEngine()

    update_cols = ['maxspeed', 'servicespeed']
    engines_data = get_lloyds_engine_data_missing_speed(pgEngine)
    
    for idx, i in enumerate(engines_data):
        if i['primemoverdescriptiveoverviewnarrative'].lower() == 'non propelled': continue

        existing_data = get_lloyds_existing_engine_data(i['maritimemobileserviceidentitymmsinumber'], pgEngine)
        print(f'existing data :: {existing_data}')

        extracted_data = extract_engine_speed_det(f"{i['primemoverdescriptiveoverviewnarrative']}\n\n{i['primemoverdescriptiveoverviewnarrative']}\n\n\n'---'", 'Answer the question according to your expertise.')
        print(extracted_data)

        if extracted_data != None and len(existing_data) > 0:
            try:
                payload = json.loads(extracted_data)
                print(payload)

                for c in update_cols:
                    if payload[c] != None and payload['maxspeed'] < 50 and payload['servicespeed'] < 50:
                        if existing_data[0][c] == None or existing_data[0][c] == 0:
                            update_sql_data(c, payload[c], i['maritimemobileserviceidentitymmsinumber'], pgEngine)

            except:
                ...



if __name__ == '__main__':
    # main()        # insert new data
    update_missing_mcr()  # find missing mcr
    # update_missing_speed()  # find missing speed


    # ------   debug and unit testing   ------

    # Design: Paxman (Group: MAN-B&W), Engine Builder: Paxman Diesels Ltd. - Colchester 1 x 18VP185, 4 Stroke, Single Acting, Vee 18 Cy. 185 x 196, Mcr: 3,500 kW (4,759 hp) at 1,800 rpm Design: GE Marine (Group: General Electric), Engine Builder: GE Marine Engi
    # prompt = '1 diesel electric oil engine & 2 gas turb. & 1 steam turb. driving 2 generators each 25,000kW 11,000V a.c.   1 generator of 9,450kW 11,000V a.c.   1 generator of 3,000kW 11,000V a.c. connected to 2 electric motors of (19,500kW) driving 2 Azimuth electric'
    # prompt = '3 diesel electric oil engines driving 3 generators each 1,900kW a.c. connected to 2 electric motors of (2,000kW) driving 2 Azimuth electric drive units Total Power:  Mcr 5,475kW (7,443hp)Max. Speed: 13.00kts, Service Speed: 10.00kts'

    # result = extract_engine_det(prompt)

    # payload = json.loads(result)
    # print(type(payload))
    # print(payload)


    # extracted_data = extract_engine_det_using_incomplete_data('Design: Weichai  (Group: Chinese Std. Type), Engine Builder: Weichai Heavy Machinery Co Ltd - China 1 x WHM8240C, 4 Stroke, Single Acting, In-Line (Vertical)', 'Answer the question according to your expertise.')
    # print(extracted_data)

    # extracted_data = extract_engine_speed_det('Design: Yanmar (Group: Yanmar), Engine Builder: Yanmar Diesel Engine Co Ltd - Japan 2 x 6AYM-STE, 4 Stroke, Single Acting, In-Line (Vertical) 6 Cy. 155 x 180, Mcr: 485 kW (659 hp) at 1,900 rpm', 'Answer the question according to your expertise.')
    # print(extracted_data)