// =============================================================================
// 01_create_order_reviews_collection.mongosh.js
// -----------------------------------------------------------------------------
// DDL for MongoDB `retail_reviews.order_reviews` (Olist order reviews, nested BSON).
//
// Source of truth: exported READ-ONLY from the live local MongoDB 8.3.11 instance
// on 2026-12-10 via listCollections + listIndexes (see 00_export_live_ddl.mongosh.js).
// This script reproduces that exact validator, validation level/action and indexes.
//
// Idempotent:
//   - If the collection does not exist -> createCollection(validator, strict, error)
//   - If it exists                     -> collMod to re-apply the same validator
//   - createIndex() is a no-op when an identical index already exists
//
// Run (PowerShell):
//   mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\01_create_order_reviews_collection.mongosh.js
// or paste into MongoDB Compass > _MONGOSH.
// Requires a user with dbAdmin/readWrite on retail_reviews (or auth disabled locally).
// =============================================================================

const DB_NAME = "retail_reviews";
const COLLECTION_NAME = "order_reviews";

const orderReviewsValidator = {
  $jsonSchema: {
    bsonType: "object",
    required: [
      "_id",
      "review_id",
      "order_id",
      "review_score",
      "comment",
      "timestamps",
      "source_lineage"
    ],
    properties: {
      _id: { bsonType: "string" },          // "{review_id}::{order_id}"
      review_id: { bsonType: "string" },
      order_id: { bsonType: "string" },
      review_score: { bsonType: "int", minimum: 1, maximum: 5 },
      comment: {
        bsonType: "object",
        required: ["title", "message"],
        properties: {
          title: { bsonType: ["string", "null"] },
          message: { bsonType: ["string", "null"] }
        }
      },
      timestamps: {
        bsonType: "object",
        required: [
          "review_creation_date_raw",
          "review_answer_timestamp_raw",
          "source_timezone_note"
        ],
        properties: {
          review_creation_date_raw: { bsonType: "string" },
          review_answer_timestamp_raw: { bsonType: "string" },
          source_timezone_note: { bsonType: "string" }
        }
      },
      source_lineage: {
        bsonType: "object",
        required: [
          "source_system",
          "source_file",
          "source_file_sha256",
          "source_row_number",
          "ingestion_run_id",
          "ingested_at_utc",
          "schema_version"
        ],
        properties: {
          source_system: { bsonType: "string" },
          source_file: { bsonType: "string" },
          source_file_sha256: { bsonType: "string" },
          source_row_number: { bsonType: "int" },
          ingestion_run_id: { bsonType: "string" },
          ingested_at_utc: { bsonType: "date" },
          schema_version: { bsonType: "string" }
        }
      }
    }
  }
};

const targetDb = db.getSiblingDB(DB_NAME);
const exists = targetDb.getCollectionNames().includes(COLLECTION_NAME);

if (!exists) {
  targetDb.createCollection(COLLECTION_NAME, {
    validator: orderReviewsValidator,
    validationLevel: "strict",
    validationAction: "error"
  });
  print(`Created ${DB_NAME}.${COLLECTION_NAME} with $jsonSchema validator (strict / error).`);
} else {
  targetDb.runCommand({
    collMod: COLLECTION_NAME,
    validator: orderReviewsValidator,
    validationLevel: "strict",
    validationAction: "error"
  });
  print(`${DB_NAME}.${COLLECTION_NAME} already exists -> validator re-applied via collMod.`);
}

// Secondary indexes (names match the live instance: review_id_1, order_id_1).
// The unique key is the composite _id "{review_id}::{order_id}", so these are NOT unique.
targetDb[COLLECTION_NAME].createIndex({ review_id: 1 }, { name: "review_id_1" });
targetDb[COLLECTION_NAME].createIndex({ order_id: 1 }, { name: "order_id_1" });

printjson(targetDb[COLLECTION_NAME].getIndexes().map(i => i.name));
print(`Documents currently in collection: ${targetDb[COLLECTION_NAME].estimatedDocumentCount()}`);
