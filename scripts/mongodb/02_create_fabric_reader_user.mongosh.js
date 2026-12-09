// =============================================================================
// 02_create_fabric_reader_user.mongosh.js
// -----------------------------------------------------------------------------
// Creates (or updates the password of) the read-only `fabric_reader` user that the
// Microsoft Fabric MongoDB connection uses through the On-Premises Data Gateway.
//
// Live state observed 2026-12-10 (usersInfo, read-only):
//   fabric_reader @ admin          roles: read on retail_reviews   SCRAM-SHA-1, SCRAM-SHA-256
//   fabric_reader @ retail_reviews roles: read on retail_reviews   SCRAM-SHA-1, SCRAM-SHA-256
// Both copies exist because the Fabric connector authenticated against different
// authSource values during troubleshooting; keep their passwords identical.
//
// Password is read interactively via passwordPrompt() — never hard-code it here.
// Use LETTERS AND DIGITS ONLY: '@' or '$' broke SCRAM auth in the Fabric connector.
//
// Run (PowerShell; mongosh must be on PATH, otherwise use Compass > _MONGOSH):
//   mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\02_create_fabric_reader_user.mongosh.js
// If authorization is enabled, connect as an admin user (userAdminAnyDatabase / root).
// =============================================================================

const USER_NAME = "fabric_reader";
const ROLES = [{ role: "read", db: "retail_reviews" }];
const AUTH_DBS = ["admin", "retail_reviews"];

const pwd = passwordPrompt();
if (!/^[A-Za-z0-9]{12,}$/.test(pwd)) {
  throw new Error("Password must be alphanumeric only and at least 12 characters.");
}

AUTH_DBS.forEach(authDb => {
  const d = db.getSiblingDB(authDb);
  if (d.getUser(USER_NAME)) {
    d.updateUser(USER_NAME, { pwd: pwd, roles: ROLES });
    print(`Updated ${USER_NAME}@${authDb}`);
  } else {
    d.createUser({ user: USER_NAME, pwd: pwd, roles: ROLES, mechanisms: ["SCRAM-SHA-256", "SCRAM-SHA-1"] });
    print(`Created ${USER_NAME}@${authDb}`);
  }
});

// Optional admin login for yourself (Compass) BEFORE enabling authorization.
// NOTE: not present on the live instance as of 2026-12-10. Uncomment to create.
// db.getSiblingDB("admin").createUser({ user: "mongo_admin", pwd: passwordPrompt(), roles: ["root"] });
