// =============================================================================
// 00_export_live_ddl.mongosh.js  (READ-ONLY)
// -----------------------------------------------------------------------------
// Prints the live validator, validation options, indexes, document count and
// user/role names (never passwords) for retail_reviews.order_reviews.
// Performs no writes.
//
// Run (PowerShell):
//   mongosh "mongodb://127.0.0.1:27017" --quiet --file .\scripts\mongodb\00_export_live_ddl.mongosh.js
// or paste into MongoDB Compass > _MONGOSH.
// =============================================================================

const DB_NAME = "retail_reviews";
const COLLECTION_NAME = "order_reviews";
const targetDb = db.getSiblingDB(DB_NAME);

print("=== Server version ===");
print(db.version());

print("\n=== Collection options (validator / validationLevel / validationAction) ===");
const infos = targetDb.getCollectionInfos({ name: COLLECTION_NAME });
printjson(infos.length ? infos[0].options : "COLLECTION_NOT_FOUND");

print("\n=== Indexes ===");
printjson(targetDb[COLLECTION_NAME].getIndexes());

print("\n=== Estimated document count ===");
print(targetDb[COLLECTION_NAME].estimatedDocumentCount());

print("\n=== Users (names, roles, mechanisms only) ===");
try {
  const users = db.getSiblingDB("admin").runCommand({ usersInfo: 1, forAllDBs: true }).users || [];
  users.forEach(u => printjson({ user: u.user, db: u.db, roles: u.roles, mechanisms: u.mechanisms }));
} catch (e) {
  print(`usersInfo not permitted for current login: ${e.message}`);
}
