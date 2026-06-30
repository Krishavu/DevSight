// MongoDB initialization script for DevSight
// This script creates the database, collections, and indexes

db = db.getSiblingDB('devsight');

// Create reports collection with validation
db.createCollection('reports', {
  validator: {
    $jsonSchema: {
      bsonType: 'object',
      required: ['report_id', 'type', 'timestamp', 'repository'],
      properties: {
        report_id: {
          bsonType: 'string',
          description: 'Unique identifier for the report'
        },
        type: {
          enum: ['pr_analysis', 'repository_scan'],
          description: 'Type of analysis performed'
        },
        timestamp: {
          bsonType: 'date',
          description: 'When the analysis was performed'
        },
        repository: {
          bsonType: 'string',
          description: 'Repository name in owner/repo format'
        }
      }
    }
  }
});

// Create indexes for reports collection
db.reports.createIndex({ 'report_id': 1 }, { unique: true, name: 'idx_report_id' });
db.reports.createIndex({ 'repository': 1, 'timestamp': -1 }, { name: 'idx_repository_timestamp' });
db.reports.createIndex({ 'pr_url': 1 }, { name: 'idx_pr_url' });
db.reports.createIndex({ 'timestamp': -1 }, { name: 'idx_timestamp' });
db.reports.createIndex({ 'type': 1, 'timestamp': -1 }, { name: 'idx_type_timestamp' });

print('Created reports collection with indexes');

// Create config collection for storing system configuration
db.createCollection('config');

// Create index for config collection
db.config.createIndex({ 'key': 1 }, { unique: true, name: 'idx_config_key' });

print('Created config collection with indexes');

// Insert default configuration
db.config.insertOne({
  key: 'monitored_repositories',
  value: [],
  updated_at: new Date()
});

db.config.insertOne({
  key: 'notification_settings',
  value: {
    notification_channels: ['github']
  },
  updated_at: new Date()
});

print('Inserted default configuration');

print('MongoDB initialization complete');
