using System;
using System.Drawing;

// Matches the source application's CatalogCardGrid.resizeEvent geometry.
internal static class CatalogCardLayout {
    internal const int CardsPerPage=16;
    const double PosterAspect=0.6893203883495146;

    internal struct Metrics {
        internal int Columns,Rows,PosterWidth,PosterHeight,CellWidth,CellHeight,Left,Top;
    }

    internal static Metrics Fit(Size viewport,int lineHeight) {
        int bestHeight=int.MinValue,bestUnused=-CardsPerPage;
        var result=new Metrics();
        for(int columns=1;columns<=CardsPerPage;columns++){
            int rows=(CardsPerPage+columns-1)/columns;
            int cellWidth=(viewport.Width-1)/columns;
            int cellHeight=(viewport.Height-1)/rows;
            bool compact=cellHeight-7<105;
            int titleSpace=compact?lineHeight+5:2*lineHeight+10;
            int verticalSpace=7+titleSpace;
            int posterHeight=Math.Min(cellHeight-verticalSpace,(int)((cellWidth-12)/PosterAspect));
            int unused=CardsPerPage-columns*rows;
            if(posterHeight<bestHeight || (posterHeight==bestHeight&&unused<=bestUnused))continue;
            bestHeight=posterHeight;bestUnused=unused;
            result.Columns=columns;result.Rows=rows;
            result.PosterHeight=Math.Max(1,posterHeight);
            result.PosterWidth=Math.Max(1,(int)(result.PosterHeight*PosterAspect));
            result.CellWidth=result.PosterWidth+12;
            result.CellHeight=result.PosterHeight+verticalSpace;
        }
        result.Left=(viewport.Width-result.Columns*result.CellWidth-1)/2;
        result.Top=(viewport.Height-result.Rows*result.CellHeight-1)/2;
        return result;
    }

    internal static Rectangle Cell(Metrics metrics,int index) {
        return new Rectangle(metrics.Left+(index%metrics.Columns)*metrics.CellWidth,
            metrics.Top+(index/metrics.Columns)*metrics.CellHeight,
            metrics.CellWidth,metrics.CellHeight);
    }
}
