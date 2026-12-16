@extends('layouts.app')
{{-- Transaction list --}}
@section('content')
<ul>
  @foreach ($journals as $j)
    <li>{{ $j->description }} <span>{{ $j->amount }}</span></li>
  @endforeach
</ul>
@endsection
