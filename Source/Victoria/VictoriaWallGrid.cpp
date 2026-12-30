#include "VictoriaWallGrid.h"

#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "DynamicMesh/MeshNormals.h"
#include "Math/RandomStream.h"

bool FVictoriaWallGrid::Initialize(FTransform InFrame, FVector InSize, double CellSize, int32 MaxCells, int32 InTileSize)
{
	Frame = InFrame;
	Size = InSize;
	Thin = Size.X < Size.Y ? (Size.X < Size.Z ? 0 : 2) : (Size.Y < Size.Z ? 1 : 2);
	U = (Thin + 1) % 3;
	V = (Thin + 2) % 3;
	if (Size.ContainsNaN() || Size.GetMin() <= 0. || !FMath::IsFinite(CellSize) || CellSize < .1 || CellSize > 1. ||
		Size[U] > CellSize * 8192 || Size[V] > CellSize * 8192) return false;
	Width = FMath::CeilToInt(Size[U] / CellSize);
	Height = FMath::CeilToInt(Size[V] / CellSize);
	TileSize = FMath::Clamp(InTileSize, 16, 256);
	TilesX = FMath::DivideAndRoundUp(Width, TileSize);
	TilesY = FMath::DivideAndRoundUp(Height, TileSize);
	if (Width > 8192 || Height > 8192 || int64(Width) * Height > MaxCells || int64(TilesX) * TilesY > 1024) return false;
	Solid.Init(true, Width * Height);
	Dirty.Init(true, TilesX * TilesY);
	Tiles.SetNum(TilesX * TilesY);
	Topology.SetNum(TilesX * TilesY);
	Triangles = 0;
	return true;
}

bool FVictoriaWallGrid::At(int32 X, int32 Y) const
{
	return X >= 0 && Y >= 0 && X < Width && Y < Height && Solid[Y * Width + X];
}

void FVictoriaWallGrid::Clear(int32 X, int32 Y)
{
	if (!At(X, Y)) return;
	Solid[Y * Width + X] = false;
	for (FIntPoint P : {FIntPoint(X, Y), FIntPoint(X-1, Y), FIntPoint(X+1, Y), FIntPoint(X, Y-1), FIntPoint(X, Y+1)})
		if (P.X >= 0 && P.Y >= 0 && P.X < Width && P.Y < Height)
			Dirty[(P.Y / TileSize) * TilesX + P.X / TileSize] = true;
}

double FVictoriaWallGrid::MissingArea(FVector Center, double Range) const
{
	const FVector P = Frame.InverseTransformPosition(Center);
	const double DX = Size[U] / Width, DY = Size[V] / Height;
	const double CX = P[U] + Size[U] * .5, CY = P[V] + Size[V] * .5;
	int32 Missing = 0;
	for (int32 Y = FMath::Max(0, FMath::FloorToInt((CY - Range) / DY)); Y <= FMath::Min(Height-1, FMath::CeilToInt((CY + Range) / DY)); ++Y)
		for (int32 X = FMath::Max(0, FMath::FloorToInt((CX - Range) / DX)); X <= FMath::Min(Width-1, FMath::CeilToInt((CX + Range) / DX)); ++X)
			Missing += !At(X, Y) && FMath::Square((X + .5) * DX - CX) + FMath::Square((Y + .5) * DY - CY) <= Range * Range;
	return Missing * DX * DY;
}

bool FVictoriaWallGrid::Carve(FVector Center, double Radius)
{
	if (Center.ContainsNaN() || !FMath::IsFinite(Radius) || Radius <= 0. || Radius > 16.) return false;
	const FVector P = Frame.InverseTransformPosition(Center);
	const double DX = Size[U] / Width, DY = Size[V] / Height;
	const int32 X0 = FMath::Clamp(FMath::FloorToInt((P[U] - Radius * 1.16 + Size[U] * .5) / DX), 0, Width-1);
	const int32 X1 = FMath::Clamp(FMath::CeilToInt((P[U] + Radius * 1.16 + Size[U] * .5) / DX), 0, Width-1);
	const int32 Y0 = FMath::Clamp(FMath::FloorToInt((P[V] - Radius * 1.16 + Size[V] * .5) / DY), 0, Height-1);
	const int32 Y1 = FMath::Clamp(FMath::CeilToInt((P[V] + Radius * 1.16 + Size[V] * .5) / DY), 0, Height-1);
	FRandomStream Noise(GetTypeHash(Center));
	FVector2d Rim[16];
	for (int32 I = 0; I < 16; ++I)
	{
		const double Angle = I * UE_TWO_PI / 16.;
		Rim[I] = FVector2d(FMath::Cos(Angle), FMath::Sin(Angle)) * Radius * Noise.FRandRange(1.f, 1.16f);
	}
	const bool bPreviouslyRequired = bCheckConnectivity;
	for (int32 Y = FMath::Max(0,Y0-1); Y <= FMath::Min(Height-1,Y1+1) && !bCheckConnectivity; ++Y)
		for (int32 X = FMath::Max(0,X0-1); X <= FMath::Min(Width-1,X1+1); ++X)
			if (!At(X,Y)) { bCheckConnectivity = true; break; }
	bool bChanged = false;
	for (int32 Y = Y0; Y <= Y1; ++Y)
		for (int32 X = X0; X <= X1; ++X)
		{
			if (!At(X, Y)) continue;
			bool bInside = true;
			for (int32 C = 0; C < 4 && bInside; ++C)
			{
				const FVector2d Corner((X + (C & 1)) * DX - Size[U] * .5 - P[U],
					(Y + (C >> 1)) * DY - Size[V] * .5 - P[V]);
				for (int32 I = 0; I < 16; ++I)
				{
					const FVector2d Edge = Rim[(I+1)%16] - Rim[I], D = Corner - Rim[I];
					if (Edge.X * D.Y - Edge.Y * D.X < 0.) { bInside = false; break; }
				}
			}
			if (bInside) { Clear(X, Y); bChanged = true; }
		}
	if (!bChanged) bCheckConnectivity = bPreviouslyRequired;
	return bChanged;
}

bool FVictoriaWallGrid::Trace(FVector Point, FVector Direction, FVector End, FVector& Exit) const
{
	if (Point.ContainsNaN() || Direction.ContainsNaN() || End.ContainsNaN()) return false;
	const FVector P = Frame.InverseTransformPosition(Point), D = Frame.InverseTransformVectorNoScale(Direction);
	double Enter = 0., Leave = FVector::Distance(Point, End);
	for (int32 Axis = 0; Axis < 3; ++Axis)
	{
		if (FMath::Abs(D[Axis]) < 1.e-9)
		{
			if (FMath::Abs(P[Axis]) > Size[Axis] * .5 + 1.e-6) return false;
			continue;
		}
		double A = (-Size[Axis] * .5 - P[Axis]) / D[Axis], B = (Size[Axis] * .5 - P[Axis]) / D[Axis];
		if (A > B) Swap(A, B);
		Enter = FMath::Max(Enter, A);
		Leave = FMath::Min(Leave, B);
	}
	if (Leave <= Enter || FMath::Abs(D[Thin]) < 1.e-6) return false;
	const double DX = Size[U] / Width, DY = Size[V] / Height;
	const FVector Start = P + D * (Enter + 1.e-7);
	const double GX = (Start[U] + Size[U] * .5) / DX, GY = (Start[V] + Size[V] * .5) / DY;
	const bool bEdgeX = FMath::Abs(D[U]) < 1.e-9 && FMath::Abs(GX - FMath::RoundToDouble(GX)) < 1.e-6;
	const bool bEdgeY = FMath::Abs(D[V]) < 1.e-9 && FMath::Abs(GY - FMath::RoundToDouble(GY)) < 1.e-6;
	int32 X = FMath::Clamp(FMath::FloorToInt(GX), 0, Width-1), Y = FMath::Clamp(FMath::FloorToInt(GY), 0, Height-1);
	const int32 SX = D[U] >= 0. ? 1 : -1, SY = D[V] >= 0. ? 1 : -1;
	const double TX = FMath::Abs(D[U]) < 1.e-9 ? TNumericLimits<double>::Max() : DX / FMath::Abs(D[U]);
	const double TY = FMath::Abs(D[V]) < 1.e-9 ? TNumericLimits<double>::Max() : DY / FMath::Abs(D[V]);
	double NextX = FMath::Abs(D[U]) < 1.e-9 ? TX : ((X + (SX > 0)) * DX - Size[U] * .5 - P[U]) / D[U];
	double NextY = FMath::Abs(D[V]) < 1.e-9 ? TY : ((Y + (SY > 0)) * DY - Size[V] * .5 - P[V]) / D[V];
	for (int32 Step = 0; Step < Width + Height + 4; ++Step)
	{
		if (At(X,Y) || (bEdgeX && At(X-1,Y)) || (bEdgeY && At(X,Y-1)) ||
			(bEdgeX && bEdgeY && At(X-1,Y-1))) return false;
		if (FMath::Min(NextX, NextY) >= Leave - 1.e-7)
		{
			Exit = Frame.TransformPosition(P + D * Leave);
			return true;
		}
		if (FMath::Abs(NextX - NextY) < 1.e-8)
		{
			if (At(X+SX, Y) || At(X, Y+SY)) return false;
			X += SX; Y += SY; NextX += TX; NextY += TY;
		}
		else if (NextX < NextY) { X += SX; NextX += TX; }
		else { Y += SY; NextY += TY; }
		if (X < 0 || Y < 0 || X >= Width || Y >= Height) return false;
	}
	return false;
}

TArray<FVictoriaWallGridQuad> FVictoriaWallGrid::Quads(int32 X0, int32 Y0, int32 X1, int32 Y1) const
{
	TArray<FVictoriaWallGridQuad> Result;
	TBitArray<> Used(false, (X1-X0) * (Y1-Y0));
	auto Index = [=](int32 X, int32 Y) { return (Y-Y0) * (X1-X0) + X-X0; };
	auto Add = [&](FIntVector A, FIntVector B, FIntVector C, FIntVector D, int32 Axis, int32 Sign)
		{ Result.Add({{A, B, C, D}, Axis, Sign}); };
	for (int32 Y = Y0; Y < Y1; ++Y)
		for (int32 X = X0; X < X1; ++X)
		{
			if (!At(X, Y) || Used[Index(X, Y)]) continue;
			int32 R = X+1, B = Y+1;
			while (R < X1 && At(R, Y) && !Used[Index(R, Y)]) ++R;
			while (B < Y1)
			{
				bool bFull = true;
				for (int32 I = X; I < R; ++I) if (!At(I, B) || Used[Index(I, B)]) { bFull = false; break; }
				if (!bFull) break;
				++B;
			}
			for (int32 J = Y; J < B; ++J) for (int32 I = X; I < R; ++I) Used[Index(I, J)] = true;
			for (int32 Side = 0; Side < 2; ++Side)
				Add({X,Y,Side}, {R,Y,Side}, {R,B,Side}, {X,B,Side}, Thin, Side ? 1 : -1);
		}
	for (int32 X = X0; X < X1; ++X)
		for (int32 Sign : {-1, 1})
			for (int32 Y = Y0; Y < Y1;)
			{
				if (!At(X,Y) || At(X+Sign,Y)) { ++Y; continue; }
				int32 B = Y+1;
				while (B < Y1 && At(X,B) && !At(X+Sign,B)) ++B;
				const int32 Edge = X + (Sign > 0);
				Add({Edge,Y,0}, {Edge,B,0}, {Edge,B,1}, {Edge,Y,1}, U, Sign);
				Y = B;
			}
	for (int32 Y = Y0; Y < Y1; ++Y)
		for (int32 Sign : {-1, 1})
			for (int32 X = X0; X < X1;)
			{
				if (!At(X,Y) || At(X,Y+Sign)) { ++X; continue; }
				int32 R = X+1;
				while (R < X1 && At(R,Y) && !At(R,Y+Sign)) ++R;
				const int32 Edge = Y + (Sign > 0);
				Add({X,Edge,0}, {R,Edge,0}, {R,Edge,1}, {X,Edge,1}, V, Sign);
				X = R;
			}
	return Result;
}

bool FVictoriaWallGrid::MakeMesh(const TArray<TSharedPtr<const TArray<FVictoriaWallGridQuad>, ESPMode::ThreadSafe>>& Parts,
	int32 Limit, UE::Geometry::FDynamicMesh3& Mesh) const
{
	using namespace UE::Geometry;
	Mesh.EnableAttributes();
	for (const auto& Part : Parts)
	{
		if (!Part) continue;
		if (Mesh.TriangleCount() + Part->Num() * 2 > Limit) return false;
		for (const auto& Quad : *Part)
		{
			int32 IDs[4];
			FVector Points[4];
			for (int32 I = 0; I < 4; ++I)
			{
				const auto Key = Quad.Corners[I];
				FVector P = FVector::ZeroVector;
				P[Thin] = (Key.Z - .5) * Size[Thin];
				P[U] = (double(Key.X) / Width - .5) * Size[U];
				P[V] = (double(Key.Y) / Height - .5) * Size[V];
				Points[I] = P;
				IDs[I] = Mesh.AppendVertex(FVector3d(Frame.TransformPosition(P)));
			}
			// Unreal front faces satisfy (C-A)x(B-A), the reverse of the usual right-handed order.
			if ((Points[1]-Points[0]).Cross(Points[2]-Points[0])[Quad.Axis] * Quad.Sign > 0.) Swap(IDs[1], IDs[3]);
			for (FIndex3i Face : {FIndex3i(IDs[0],IDs[1],IDs[2]), FIndex3i(IDs[0],IDs[2],IDs[3])})
			{
				const int32 T = Mesh.AppendTriangle(Face);
				if (T < 0) return false;
				FIndex3i UVs;
				for (int32 C = 0; C < 3; ++C)
				{
					const FVector P = Frame.InverseTransformPosition(FVector(Mesh.GetVertex(Face[C])));
					const int32 A = (Quad.Axis+1)%3, B = (Quad.Axis+2)%3;
					UVs[C] = Mesh.Attributes()->PrimaryUV()->AppendElement(FVector2f(P[A]/Size[A]+.5, P[B]/Size[B]+.5));
				}
				Mesh.Attributes()->PrimaryUV()->SetTriangle(T, UVs);
			}
		}
	}
	FMeshNormals::InitializeOverlayToPerTriangleNormals(Mesh.Attributes()->PrimaryNormals());
	return Mesh.CheckValidity({}, EValidityCheckFailMode::ReturnOnly);
}

FIntRect FVictoriaWallGrid::TileRect(int32 Index) const
{
	const FIntPoint Min(Index % TilesX * TileSize, Index / TilesX * TileSize);
	return FIntRect(Min, FIntPoint(FMath::Min(Min.X+TileSize, Width), FMath::Min(Min.Y+TileSize, Height)));
}

FVictoriaWallTileTopology FVictoriaWallGrid::Label(int32 Index, TArray<uint16>& Labels) const
{
	const FIntRect Rect = TileRect(Index);
	const int32 W = Rect.Width(), H = Rect.Height();
	FVictoriaWallTileTopology Result;
	Labels.Init(MAX_uint16, W*H);
	TArray<int32> Queue;
	for (int32 Seed = 0; Seed < W*H; ++Seed)
	{
		if (Labels[Seed] != MAX_uint16 || !At(Rect.Min.X + Seed%W, Rect.Min.Y + Seed/W)) continue;
		const uint16 ID = uint16(Result.Islands.Num());
		auto& Island = Result.Islands.AddDefaulted_GetRef();
		Island.Bounds = FIntRect(Width, Height, 0, 0);
		Queue.Reset(); Queue.Add(Seed); Labels[Seed] = ID;
		for (int32 Head = 0; Head < Queue.Num(); ++Head)
		{
			const int32 X = Queue[Head] % W, Y = Queue[Head] / W;
			const FIntPoint Cell(Rect.Min.X + X, Rect.Min.Y + Y);
			Island.Bounds.Min = Island.Bounds.Min.ComponentMin(Cell);
			Island.Bounds.Max = Island.Bounds.Max.ComponentMax(Cell + FIntPoint(1, 1));
			Island.bAnchored |= Cell.X == 0 || Cell.Y == 0 || Cell.X == Width-1 || Cell.Y == Height-1;
			for (FIntPoint P : {FIntPoint(X-1,Y), FIntPoint(X+1,Y), FIntPoint(X,Y-1), FIntPoint(X,Y+1)})
				if (P.X >= 0 && P.Y >= 0 && P.X < W && P.Y < H && Labels[P.Y*W+P.X] == MAX_uint16 &&
					At(Rect.Min.X+P.X, Rect.Min.Y+P.Y))
					{ Labels[P.Y*W+P.X] = ID; Queue.Add(P.Y*W+P.X); }
		}
		Island.Cells = Queue.Num();
	}
	for (int32 Y = 0; Y < H; ++Y) { Result.Edges[0].Add(Labels[Y*W]); Result.Edges[1].Add(Labels[Y*W+W-1]); }
	for (int32 X = 0; X < W; ++X) { Result.Edges[2].Add(Labels[X]); Result.Edges[3].Add(Labels[(H-1)*W+X]); }
	return Result;
}

bool FVictoriaWallGrid::Release(double IslandExtent, TArray<FVictoriaWallFragment>& Fragments)
{
	TArray<int32> First;
	First.Add(0);
	TArray<uint16> Labels;
	for (int32 I = 0; I < Tiles.Num(); ++I)
	{
		if (!Topology[I])
		{
			Topology[I] = MakeShared<FVictoriaWallTileTopology, ESPMode::ThreadSafe>(Label(I, Labels));
			++LabeledTiles;
		}
		First.Add(First[I] + Topology[I]->Islands.Num());
	}
	TArray<int32> Parent;
	Parent.SetNumUninitialized(First.Last());
	for (int32 I = 0; I < Parent.Num(); ++I) Parent[I] = I;
	auto Find = [&Parent](int32 I)
	{
		while (Parent[I] != I) I = Parent[I] = Parent[Parent[I]];
		return I;
	};
	auto Join = [&](int32 A, int32 SideA, int32 B, int32 SideB)
	{
		const auto& EdgeA = Topology[A]->Edges[SideA];
		const auto& EdgeB = Topology[B]->Edges[SideB];
		for (int32 I = 0; I < EdgeA.Num(); ++I)
			if (EdgeA[I] != MAX_uint16 && EdgeB[I] != MAX_uint16)
			{
				const int32 RootA = Find(First[A] + EdgeA[I]);
				Parent[RootA] = Find(First[B] + EdgeB[I]);
			}
	};
	for (int32 I = 0; I < Tiles.Num(); ++I)
	{
		if (I % TilesX + 1 < TilesX) Join(I, 1, I+1, 0);
		if (I + TilesX < Tiles.Num()) Join(I, 3, I+TilesX, 2);
	}
	TArray<FVictoriaWallTileTopology::FIsland> Whole;
	Whole.SetNum(First.Last());
	for (auto& Island : Whole) Island.Bounds = FIntRect(Width, Height, 0, 0);
	for (int32 I = 0; I < Tiles.Num(); ++I)
		for (int32 ID = 0; ID < Topology[I]->Islands.Num(); ++ID)
		{
			const auto& Part = Topology[I]->Islands[ID];
			auto& Island = Whole[Find(First[I] + ID)];
			Island.Cells += Part.Cells;
			Island.bAnchored |= Part.bAnchored;
			Island.Bounds.Min = Island.Bounds.Min.ComponentMin(Part.Bounds.Min);
			Island.Bounds.Max = Island.Bounds.Max.ComponentMax(Part.Bounds.Max);
		}
	for (int32 Root = 0; Root < Whole.Num(); ++Root)
	{
		const auto& Island = Whole[Root];
		const FIntRect& B = Island.Bounds;
		if (!Island.Cells || Island.bAnchored || IslandExtent <= 0. || B.Width()*Size[U]/Width > IslandExtent*2 ||
			B.Height()*Size[V]/Height > IslandExtent*2 || Size[Thin] > IslandExtent*2) continue;
		TArray<int32> Cells;
		for (int32 Y = B.Min.Y/TileSize; Y <= (B.Max.Y-1)/TileSize; ++Y)
			for (int32 X = B.Min.X/TileSize; X <= (B.Max.X-1)/TileSize; ++X)
			{
				const int32 I = Y*TilesX + X;
				const FIntRect Rect = TileRect(I);
				Label(I, Labels);
				for (int32 Cell = 0; Cell < Labels.Num(); ++Cell)
					if (Labels[Cell] != MAX_uint16 && Find(First[I] + Labels[Cell]) == Root)
						Cells.Add((Rect.Min.Y + Cell/Rect.Width()) * Width + Rect.Min.X + Cell%Rect.Width());
			}
		FVictoriaWallGrid Piece;
		Piece.Frame = Frame; Piece.Size = Size; Piece.Thin = Thin; Piece.U = U; Piece.V = V;
		Piece.Width = Width; Piece.Height = Height;
		Piece.Solid.Init(false, Solid.Num());
		for (int32 Cell : Cells) Piece.Solid[Cell] = true;
		TArray<TSharedPtr<const TArray<FVictoriaWallGridQuad>, ESPMode::ThreadSafe>> Part;
		Part.Add(MakeShared<TArray<FVictoriaWallGridQuad>, ESPMode::ThreadSafe>(Piece.Quads(B.Min.X,B.Min.Y,B.Max.X,B.Max.Y)));
		FVictoriaWallFragment Fragment;
		if (!Piece.MakeMesh(Part, 2048, Fragment.Mesh)) continue;
		if (Fragments.Num() >= 128) return false;
		for (int32 ID : Fragment.Mesh.VertexIndicesItr()) Fragment.Bounds += FVector(Fragment.Mesh.GetVertex(ID));
		Fragments.Add(MoveTemp(Fragment));
		ReleasedCells.Append(Cells);
	}
	// Removal waits until every island is collected so relabelled tiles match the joined roots.
	for (int32 Cell : ReleasedCells)
	{
		Clear(Cell%Width, Cell/Width);
		Topology[Cell/Width/TileSize*TilesX + Cell%Width/TileSize].Reset();
	}
	return true;
}

bool FVictoriaWallGrid::Build(const FVictoriaWallGrid* Previous, int32 TriangleLimit, double IslandExtent,
	TArray<FVictoriaWallTileMesh>& Changed, TArray<FVictoriaWallFragment>& Fragments, int32& BuiltTiles)
{
	if (Previous && (Previous->Width != Width || Previous->Height != Height || Previous->TileSize != TileSize ||
		!Previous->Size.Equals(Size) || !Previous->Frame.Equals(Frame))) return false;
	if (Previous) { Tiles = Previous->Tiles; Topology = Previous->Topology; }
	ReleasedCells.Reset();
	LabeledTiles = 0;
	// Cached connectivity is only stale for tiles whose cells changed.
	for (int32 I = 0; I < Tiles.Num(); ++I)
		if (Dirty[I]) Topology[I].Reset();
	if (bCheckConnectivity && !Release(IslandExtent, Fragments)) return false;
	int32 QuadsCount = 0;
	for (const auto& Patch : Tiles) if (Patch) QuadsCount += Patch->Num();
	for (int32 I = 0; I < Tiles.Num(); ++I)
	{
		if (!Dirty[I] && Tiles[I]) continue;
		const FIntRect R = TileRect(I);
		auto Patch = MakeShared<TArray<FVictoriaWallGridQuad>, ESPMode::ThreadSafe>(Quads(R.Min.X,R.Min.Y,R.Max.X,R.Max.Y));
		QuadsCount += Patch->Num() - (Tiles[I] ? Tiles[I]->Num() : 0);
		Tiles[I] = Patch;
		++BuiltTiles;
	}
	Triangles = QuadsCount * 2;
	if (Triangles > TriangleLimit) return false;
	for (int32 I = 0; I < Tiles.Num(); ++I)
	{
		if (Previous && Tiles[I] == Previous->Tiles[I]) continue;
		auto& Item = Changed.AddDefaulted_GetRef();
		Item.Tile = I;
		if (!MakeMesh({Tiles[I]}, TriangleLimit, Item.Mesh)) return false;
	}
	Dirty.Init(false, Tiles.Num());
	bCheckConnectivity = false;
	return true;
}

int32 FVictoriaWallGrid::RemovedCells() const { return Solid.Num() - Solid.CountSetBits(); }

int64 FVictoriaWallGrid::AllocatedBytes() const
{
	int64 Bytes = Solid.GetAllocatedSize() + Dirty.GetAllocatedSize() + Tiles.GetAllocatedSize() + ReleasedCells.GetAllocatedSize() +
		Topology.GetAllocatedSize();
	for (const auto& Patch : Tiles) if (Patch) Bytes += Patch->GetAllocatedSize();
	for (const auto& Item : Topology)
		if (Item)
		{
			Bytes += sizeof(*Item) + Item->Islands.GetAllocatedSize();
			for (const auto& Edge : Item->Edges) Bytes += Edge.GetAllocatedSize();
		}
	return Bytes;
}
