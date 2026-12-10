// Run in Neo4j Browser after `onewayout push-neo4j`. Same questions the Relate store answers.

// 1. Single-route roads and the homes on them (Berkeley: 731 roads, 4,643 homes)
MATCH ()-[r:ROAD]->() WHERE r.single_route RETURN count(r) AS roads, sum(r.homes) AS homes;

// 2. Homes behind Panoramic Way (218): the road everything on Panoramic Hill leaves through
MATCH ()-[r:ROAD {id: 8439}]->() RETURN r.name AS name, r.trapped_homes AS trapped;

// 3. Junctions inside a wildfire circle, by the point index (65 within 400 m)
MATCH (j:Junction) WHERE point.distance(j.location, point({latitude: 37.867, longitude: -122.251})) < 400
RETURN count(j) AS junctions;

// 4. City SB 99 table rows that sit on a single-route road (134 of 141)
MATCH (c:CityListing)-[:NAMES]->(:Street)-[:TOUCHES]->(:Junction)-[r:ROAD]-() WHERE r.single_route
RETURN count(DISTINCT c) AS listings;

// 5. See the Panoramic Hill chokepoint
MATCH p = (s:Street {key: 'panoramic way'})-[:TOUCHES]->(:Junction)-[:ROAD {single_route: true}]-(:Junction) RETURN p;
