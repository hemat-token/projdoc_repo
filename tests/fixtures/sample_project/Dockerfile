FROM golang:1.22 AS build
WORKDIR /src
ENV GOFLAGS=-mod=readonly
FROM alpine:3.19
EXPOSE 8080
CMD ["/app"]
