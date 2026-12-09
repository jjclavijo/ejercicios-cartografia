import marimo

__generated_with = "0.15.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import pyproj as prj
    return (prj,)


@app.cell
def _(prj):
    gk_intl= prj.CRS(proj="tmerc", lat_0=-90 ,lon_0=-72 ,k=1 ,x_0=1500000 ,y_0=0 ,ellps="intl" ,units="m")

    gk_wg= prj.CRS(proj="tmerc", lat_0=-90 ,lon_0=-72 ,k=1 ,x_0=1500000 ,y_0=0 ,ellps="WGS84" ,units="m")

    ll_intl= prj.CRS(proj='longlat',ellps='intl')
    ll_wg= prj.CRS(proj='longlat',ellps='WGS84')

    cart_intl= prj.CRS(proj='geocent',ellps='intl')
    cart_wg= prj.CRS(proj='geocent',ellps='WGS84')
    return cart_intl, gk_intl


@app.cell
def _(cart_intl, gk_intl, prj):
    gk_a_cart_intl = prj.Transformer.from_crs(gk_intl,cart_intl)
    return (gk_a_cart_intl,)


@app.cell
def _(gk_a_cart_intl):
    gk_a_cart_intl.transform(1587104,5058692,0)
    return


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
