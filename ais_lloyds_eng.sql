-- PostgreSQL query --
	
select al.maritimemobileserviceidentitymmsinumber, al.primemoverdescriptivenarrative, al.primemoverdescriptiveoverviewnarrative, ale.*
FROM public.ais_lloyds al
inner join public.ais_lloyds_eng ale on ale.mmsi = al.maritimemobileserviceidentitymmsinumber
where ale.mcr is not null --and ale.consumption is null
order by al.maritimemobileserviceidentitymmsinumber


SELECT al.maritimemobileserviceidentitymmsinumber, al.primemoverdescriptivenarrative, al.primemoverdescriptiveoverviewnarrative, ale.*
FROM public.ais_lloyds al
LEFT JOIN public.ais_lloyds_eng ale on ale.mmsi = al.maritimemobileserviceidentitymmsinumber
WHERE ale.mcr IS NOT null AND (ale.maxspeed IS null AND ale.servicespeed IS null AND ale.speed IS null) AND ale.mmsi IS NOT null
ORDER BY al.maritimemobileserviceidentitymmsinumber


with ll as (
	select *,
		row_number() OVER (PARTITION BY "mmsi" ORDER BY "mmsi" ASC) AS rowcount
	from public.ais_lloyds_eng
)
delete from public.ais_lloyds_eng
where "mmsi" in (
	select "mmsi"
	from ll
	where rowcount > 1
)
AND "created" >= '2026-01-01'



SELECT vz."tsDetected" AS datetime_entry, 
	vz.mmsi, 
	vz."navStatusDesc", 
	vz.longitude, 
	vz.latitude,
	CASE 
		WHEN vz.zone = 10 THEN 'TSS-Northbound'
		WHEN vz.zone = 11 THEN 'TSS-Southbound'
	END AS direction,
	vl.imoshipno, 
	vl.shipname, 
	vl.callsign, 
	vl.flagname, 
	vl.shiptype,
	vl.draught,
	vp.sog,
	vp.cog,
	vp.rot,
	vp."trueHeading",
	vs.destination
FROM public.ais_vesselinzone vz
LEFT JOIN public.ais_lloyds vl ON vl.maritimemobileserviceidentitymmsinumber = vz.mmsi
INNER JOIN public.ais_position vp ON vp.mmsi = vz.mmsi
INNER JOIN public.ais_static vs ON vs.mmsi = vz.mmsi
WHERE vz.mmsi = 533131021 
	AND vz."tsOut" IS null 
	AND vz.zone IN (10, 11)


SELECT vz."tsDetected" AS datetime_entry, 
	vz.mmsi, 
	vz."navStatusDesc", 
	vz.longitude, 
	vz.latitude,
	CASE 
		WHEN vz.zone = 10 THEN 'TSS-Northbound'
		WHEN vz.zone = 11 THEN 'TSS-Southbound'
	END AS direction,
	vl.imoshipno, 
	vl.shipname, 
	vl.callsign, 
	vl.flagname, 
	vl.shiptype,
	vl.draught,
	vp.sog,
	vp.cog,
	vp.rot,
	vp."trueHeading",
	vs.destination
FROM public.ais_vesselinzone vz
LEFT JOIN public.ais_lloyds vl ON vl.maritimemobileserviceidentitymmsinumber = vz.mmsi
INNER JOIN public.ais_position vp ON vp.mmsi = vz.mmsi
INNER JOIN public.ais_static vs ON vs.mmsi = vz.mmsi
WHERE vz."tsOut" IS null 
	AND vz.zone IN (10, 11)	
ORDER BY datetime_entry


SELECT * 
FROM public.ais_vesselinzone
WHERE zone = 10 AND "tsOut" IS NULL 
	AND mmsi IN (
		SELECT mmsi
		FROM public.ais_vesselinzone
		WHERE zone = 1 AND "tsOut" IS NULL 	
	)


UPDATE public.ais_vesselinzone
SET "tsOut" = now()
WHERE mmsi IN (
	SELECT mmsi --,* 
	FROM public.ais_vesselinzone
	WHERE zone = 10 AND "tsOut" IS NULL 
		AND mmsi IN (
			SELECT mmsi
			FROM public.ais_vesselinzone
			WHERE zone = 5 AND "tsOut" IS NULL 	
		)
	ORDER BY "tsDetected"
) 
AND zone = 10 
AND "tsOut" IS NULL 
AND "tsDetected" < '2025-08-28 14:11:28.187'