# Initialize the Saathi MongoDB database using environment variables / .env
$ErrorActionPreference = "Stop"
python -m saathi_db.init_db @args
