### Initial goals
- **One base type**: Boots
- **Magic Rarity**
- **Exactly 2 mods**
- **Instant Buyout**
- **LotD League**
- **"Endgame" level range: 65+**

### To connect in bash
docker exec -it poe2-postgres psql -U admin_todo -d db_todo -c "ALTER ROLE admin_todo SET search_path TO poe, public"; //first, time, sets correct search path

docker exec -it poe2-postgres psql -U admin_todo -d db_todo //every time beyond the first


(placeholder values)

curl 'https://www.pathofexile.com/api/trade2/search/poe2/Fate%20of%20the%20Vaal' \
  --compressed \
  -X POST \
  -H 'User-Agent: Mozilla/5.0 (X11; Linux x86_64; rv:144.0) Gecko/20100101 Firefox/144.0' \
  -H 'Accept: */*' \
  -H 'Accept-Language: en-US,en;q=0.5' \
  -H 'Accept-Encoding: gzip, deflate, br, zstd' \
  -H 'Content-Type: application/json' \
  -H 'X-Requested-With: XMLHttpRequest' \
  -H 'Origin: https://www.pathofexile.com' \
  -H 'Connection: keep-alive' \
  -H 'Referer: https://www.pathofexile.com/trade2/search/poe2/Fate%20of%20the%20Vaal' \
  -H 'Cookie: cf_clearance=.5FNep3EEjf5MI4HpLt3MkEaVMm7dHiY.hKkOvFH12E-1772119710-1.2.1.1-Ss6JTRuyDrA0jmURv7DSJSv1hL.HO3aaWEQJVVJs3hdmQqEYKdIujzwjBCOLxkIS8dSt4SLOyJvX9PkOjsV4IkfgMZqWRKJQgGBVgD5UYVYDCMPkH3nTCZFUllEFGZW5axf55tLDXJFpkmlsoSS573mSIl0Cj3zTtwTMfafzKamtNP6YdIpGRhfy7TanqOGbHMgZYhOki.6PJ4ehx4pCTrHLcbcFFBWjqRIlU1TNx1SIgXWzmYhhAPU6obxT3dke; POESESSID=5bc0cd990591ac699698461a1a2c708f' \
  -H 'Sec-Fetch-Dest: empty' \
  -H 'Sec-Fetch-Mode: cors' \
  -H 'Sec-Fetch-Site: same-origin' \
  -H 'DNT: 1' \
  -H 'Sec-GPC: 1' \
  -H 'Priority: u=0' \
  --data-raw '
{"query":
    {"status":
        {"option":"securable"},
        "stats":[{"type":"and","filters":[],"disabled":false}],"filters":{"type_filters":{"filters":{"category":{"option":"armour.boots"},"rarity":{"option":"magic"},"ilvl":{"min":65}},"disabled":false},"misc_filters":{"disabled":false,"filters":{"identified":{"option":"true"}}}}},"sort":{"price":"asc"}}'

### thoughts on future work

- Work on log(price) to account for strong multiplicative effects

log(price) proportional to:
- type effect
- item level
- mod effects
- error

 Hierarchical "type effect" parameters:
- typeeffect(t) ~ Normal(mu_(type), sigma_(type))
- mu_type ~ Normal(0, 1)  (mean effect of type, i.e. mean effect of veteran boots)
- sigma_type ~ half normal(s)? exponential(lambda)? more research 

mod effect parameters... context of "slot value", i.e, lack of mod has value in itself
- slot value = f(mod_family, roll_strength)... could also just treat no mod same as a mod

but also "latent factors" to explore interactions... like +armor and %armor synergize so we need to explore latent factors (dot products), but %chaos res is good by itself so we need ""linear"" interactions (along the lines of weight*rollvalue)


y_i = log(price_i)
x_i: spares feature vector, mod strength
other covariates; ilvl, type, defense profile


likelihood: y_1 ~ StudentT(v, mu_i, sigma)
mu_i = alpha +
type_effect(type_i) +
defense_effect(def_i) +
beta_ilvl * ilvl_i +
sum of (isolated) mod weight * mod value +
0.5 * 0.5 * Σ_{f=1}^d [ (Σ_k v_{k,f} x_{ik})^2 − Σ_k (v_{k,f}^2 x_{ik}^2) ] (interactive)














