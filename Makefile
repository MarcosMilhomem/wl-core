# Encaminha para dev.sh — a lógica vive lá, para funcionar também onde não há `make`
# (Windows). Alvo novo aqui exige alvo correspondente no script.
.PHONY: setup generate migrate db-test test test-api test-web dev dev-api dev-web

setup generate migrate db-test test test-api test-web dev dev-api dev-web:
	@./dev.sh $@
