proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_set_header Host $http_host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $http_host;

# Forward auth, correlation, and W3C trace context headers verbatim
proxy_set_header Authorization $http_authorization;
proxy_set_header X-Correlation-ID $http_x_correlation_id;
proxy_set_header traceparent $http_traceparent;
proxy_set_header tracestate $http_tracestate;

# Strip any upstream CORS headers so Nginx remains the sole external CORS authority
proxy_hide_header Access-Control-Allow-Origin;
proxy_hide_header Access-Control-Allow-Methods;
proxy_hide_header Access-Control-Allow-Headers;
proxy_hide_header Access-Control-Allow-Credentials;
proxy_hide_header Access-Control-Expose-Headers;

proxy_connect_timeout 5s;
proxy_send_timeout    60s;
proxy_read_timeout    60s;
