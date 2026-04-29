# Architecture

```text
Internet
   |
   v
Host/IP:8080
   |
   v
Docker Nginx reverse proxy
   |
   | writes JSON logs to named volume: HNG-nginx-logs
   v
Nextcloud container: kefaslungu/hng-nextcloud

Detector container:
- mounts HNG-nginx-logs read-only
- tails /var/log/nginx/hng-access.log
- tracks per-IP and global sliding windows
- recalculates baseline every 60 seconds
- sends Slack alerts
- blocks IPs using iptables
- serves dashboard on port 9000
```
