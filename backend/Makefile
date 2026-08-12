run-cache:
	uvicorn src.caching.main:app --reload --host 0.0.0.0 --port 8000
	
run-token-bucket:
	uvicorn src.token_bucket.main:app --reload --host 0.0.0.0 --port 8000

run-3:
	uvicorn src.rest_grpc_graphql.main:app --reload --host 0.0.0.0 --port 8000

run-grpc-server:
	python -m src.rest_grpc_graphql.grpc_service.server

run-grpc-client:
	python -m src.rest_grpc_graphql.grpc_service.client fcc47873-bc02-4846-927d-a9560c158cdb